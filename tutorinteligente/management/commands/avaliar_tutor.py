"""Roda o eval do Tutor com IA: python manage.py avaliar_tutor

Cada caso de evals/tutor/casos.json passa pelo caminho real da tela
(Tutor.acao), num banco SQLite temporário, e é corrigido por checagens
automáticas e por um juiz (Claude Sonnet 5.5). Isso chama a API e custa.

Saída em .claude/hillclimb/tutor/<variante>/:
  results.jsonl   uma linha por (caso, repetição), gravada assim que termina
  traces/         a conversa completa de cada caso
  errors.jsonl    tentativas que falharam antes de poder ser corrigidas
"""

import hashlib
import json
import math
import random
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as TempoEsgotado
from pathlib import Path

import anthropic
from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, connections

from tutorinteligente import avaliacao, materiais
from tutorinteligente.agentes.tutor import Tutor
from tutorinteligente.agentes.tutor_llm import SYSTEM_PROMPT, RespostaTutor
from tutorinteligente.models import Estudante, Estudante_Estado

BASE = Path(settings.BASE_DIR)
CASOS = BASE / "evals" / "tutor" / "casos.json"
FLUXO = BASE / ".claude" / "hillclimb" / "tutor"
ARQUIVOS_DO_HARNESS = [
    "tutorinteligente/management/commands/avaliar_tutor.py",
    "tutorinteligente/avaliacao.py",
    "evals/tutor/casos.json",
    "evals/tutor/materiais/apostila-ciclo-da-agua.md",
    "evals/tutor/materiais/apostila-com-instrucao.txt",
]


class Command(BaseCommand):
    help = "Roda o eval do Tutor com IA (chama a API do Claude e custa)."

    def add_arguments(self, parser):
        parser.add_argument("--variant", default="baseline", help="baseline, v1, v2...")
        parser.add_argument("--model", default=None, help="Modelo do tutor (padrão: STI_LLM_MODELO).")
        parser.add_argument("--judge-model", default=avaliacao.MODELO_JUIZ)
        parser.add_argument("--reps", type=int, default=2)
        parser.add_argument("--timeout-s", type=int, default=300, help="Teto de tempo por caso.")
        parser.add_argument("--paralelo", type=int, default=4)
        parser.add_argument("--casos", nargs="*", help="Rodar só estes ids (piloto).")
        parser.add_argument(
            "--approve-harness", action="store_true", help="Aprova a versão atual do executor, do corretor e dos casos."
        )

    def handle(self, *args, **opcoes):
        if opcoes["variant"] != "baseline" and not opcoes["variant"][1:].isdigit():
            raise CommandError("A variante deve se chamar baseline, v1, v2...")
        self._conferir_harness(opcoes["approve_harness"])

        casos = json.loads(CASOS.read_text())
        if opcoes["casos"]:
            casos = [c for c in casos if c["id"] in opcoes["casos"]]
        saida = FLUXO / opcoes["variant"]
        (saida / "traces").mkdir(parents=True, exist_ok=True)
        self._escrever_estado()

        settings.STI_LLM_ATIVO = True
        # O contexto dos materiais (Haiku) não entra no custo medido: fica desligado no eval.
        settings.STI_CONTEXTUALIZAR = False
        settings.STI_CLASSIFICAR = False  # idem para o classificador de conceitos (Haiku)
        if opcoes["model"]:
            settings.STI_LLM_MODELO = opcoes["model"]
        self.modelo = settings.STI_LLM_MODELO
        self.modelo_juiz = opcoes["judge_model"]
        self.saida = saida
        self.juiz = avaliacao.cliente()

        feitos = self._ja_feitos(saida / "results.jsonl")
        tarefas = [(c, r) for c in casos for r in range(opcoes["reps"]) if (c["id"], r) not in feitos]
        self.stdout.write(
            f"{len(tarefas)} tentativas ({len(casos)} casos x {opcoes['reps']} reps, "
            f"{len(feitos)} já feitas) | tutor {self.modelo} | juiz {self.modelo_juiz}"
        )

        self._preflight()
        banco = self._criar_banco_temporario()
        inicio = time.monotonic()
        try:
            with ThreadPoolExecutor(max_workers=opcoes["paralelo"]) as pool:
                futuros = [(c, r, pool.submit(self._rodar, c, r)) for c, r in tarefas]
                for caso, rep, futuro in futuros:
                    try:
                        futuro.result(timeout=opcoes["timeout_s"])
                    except TempoEsgotado:
                        self._erro(caso, rep, "timeout", f"passou de {opcoes['timeout_s']}s")
        finally:
            connection.creation.destroy_test_db(banco, verbosity=0)
        self._resumo(saida, time.monotonic() - inicio)

    # -- um caso -----------------------------------------------------------
    def _rodar(self, caso, rep):
        try:
            return self._rodar_caso(caso, rep)
        except Exception as erro:  # o executor nunca derruba a rodada inteira
            self._erro(caso, rep, "erro_do_executor", repr(erro))
        finally:
            connections.close_all()

    def _rodar_caso(self, caso, rep):
        usuario = User.objects.create_user(f"eval_{caso['id']}_{rep}_{random.randrange(10**6)}")
        tutor = Tutor()
        estudante = tutor.acao("estudante_entrou", usuario)
        estudante.escolaridade = caso["escolaridade"]
        estudante.save()
        if caso.get("material"):
            caminho = CASOS.parent / caso["material"]
            materiais.salvar_material(estudante, SimpleUploadedFile(caminho.name, caminho.read_bytes()))

        inicio = time.monotonic()
        if caso["nao_entendeu"]:
            resposta = tutor.acao("estudante_nao_aprendeu", usuario, caso["pergunta"])
        else:
            resposta = tutor.acao("estudante_perguntou", usuario, caso["pergunta"])
        latencia = time.monotonic() - inicio

        if tutor.falha_ia or not isinstance(resposta, RespostaTutor):
            return self._erro(caso, rep, "erro_da_api", repr(tutor.erro_ia))
        if resposta.modelo and not resposta.modelo.startswith(self.modelo):
            return self._erro(
                caso,
                rep,
                "modelo_diferente",
                f"pedido {self.modelo}, servido {resposta.modelo}",
                modelo=resposta.modelo,
                uso=resposta.uso,
            )

        status = "truncated" if resposta.stop_reason == "max_tokens" else "ok"
        automaticas = avaliacao.checagens_automaticas(
            resposta.explicacao, resposta.buscas or resposta.materiais_no_contexto
        )
        explicacoes, uso_juiz = {}, {}
        if resposta.recusada:
            notas = {c: 0.0 for c in avaliacao.CRITERIOS[caso["tags"][0]]}
            notas["aprovado"] = 0.0
            explicacoes["aprovado"] = "O tutor recusou responder."
        else:
            try:
                do_juiz, explicacoes, resposta_juiz = avaliacao.julgar(
                    self.juiz,
                    caso,
                    resposta.explicacao,
                    avaliacao.textos_das_fontes(resposta.mensagens),
                    modelo=self.modelo_juiz,
                )
            except (anthropic.AnthropicError, avaliacao.RecusaDoJuiz, ValueError, KeyError) as erro:
                return self._erro(caso, rep, "erro_do_juiz", repr(erro), modelo=resposta.modelo, uso=resposta.uso)
            uso_juiz = _uso(resposta_juiz.usage)
            notas = avaliacao.nota_final(caso["tags"][0], automaticas, do_juiz)

        self._gravar_trace(caso, rep, resposta)
        linha = {
            "prompt_id": caso["id"],
            "rep": rep,
            "prompt": caso["pergunta"],
            "tags": caso["tags"],
            "stop_reason": resposta.stop_reason,
            "status": status,
            "grade": notas,
            "explanation": {k: v for k, v in explicacoes.items() if k in notas},
            "model": resposta.modelo,
            "usage": resposta.uso,
            "judge_model": self.modelo_juiz if uso_juiz else None,
            "judge_usage": uso_juiz or None,
            "latency_s": round(latencia, 2),
            "tool_calls": len(resposta.buscas),
            "palavras": len(resposta.explicacao.split()),
            "meta": {
                "escolaridade": caso["escolaridade"],
                "esperado": caso["esperado"],
                "buscas": [[b.ferramenta, b.consulta, b.resultados] for b in resposta.buscas],
            },
        }
        with open(self.saida / "results.jsonl", "a") as arquivo:
            arquivo.write(json.dumps(linha, ensure_ascii=False) + "\n")
        marca = "ok " if notas["aprovado"] == 1.0 else "X  "
        self.stdout.write(f"{marca}{caso['id']} rep{rep} ({latencia:.0f}s, {len(resposta.buscas)} buscas)")

    def _gravar_trace(self, caso, rep, resposta):
        turnos = [{"role": "system", "content": SYSTEM_PROMPT}]
        for mensagem in resposta.mensagens:
            conteudo = mensagem["content"]
            if isinstance(conteudo, str):
                turnos.append({"role": mensagem["role"], "content": conteudo})
                continue
            for bloco in conteudo:
                tipo = bloco["type"] if isinstance(bloco, dict) else bloco.type
                if isinstance(bloco, dict) and tipo == "text":
                    turnos.append({"role": mensagem["role"], "content": bloco["text"]})
                elif tipo == "search_result":  # material do aluno enviado inteiro
                    texto = "\n".join(t["text"] for t in bloco["content"])
                    turnos.append({"role": "user", "content": f"[material: {bloco['title']}]\n{texto}"})
                elif tipo == "text":
                    turnos.append({"role": "assistant", "content": bloco.text})
                elif tipo == "tool_use":
                    turnos.append(
                        {
                            "role": "tool_call",
                            "name": bloco.name,
                            "content": json.dumps(bloco.input, ensure_ascii=False, indent=2),
                        }
                    )
                elif tipo == "tool_result":
                    turnos.append(
                        {"role": "tool_result", "content": json.dumps(bloco["content"], ensure_ascii=False, indent=2)}
                    )
        turnos.append({"role": "assistant", "content": f"[resposta mostrada ao aluno]\n{resposta.explicacao}"})
        caminho = self.saida / "traces" / f"{caso['id']}_rep{rep}.json"
        caminho.write_text(json.dumps(turnos, ensure_ascii=False, indent=2))

    def _erro(self, caso, rep, classe, detalhe, modelo=None, uso=None):
        linha = {"prompt_id": caso["id"], "rep": rep, "class": classe, "detail": detalhe, "model": modelo, "usage": uso}
        with open(self.saida / "errors.jsonl", "a") as arquivo:
            arquivo.write(json.dumps(linha, ensure_ascii=False) + "\n")
        self.stderr.write(f"ERRO {caso['id']} rep{rep}: {classe} {detalhe}")

    # -- infraestrutura ----------------------------------------------------
    def _preflight(self):
        """Uma chamada mínima antes da rodada: credencial ou modelo inválido falham aqui, uma vez."""
        try:
            for modelo in {self.modelo, self.modelo_juiz}:
                self.juiz.messages.create(
                    model=modelo, max_tokens=16, messages=[{"role": "user", "content": "Responda: ok"}]
                )
        except anthropic.AnthropicError as erro:
            raise CommandError(f"A API do Claude recusou a chamada de teste: {erro!r}") from erro

    def _criar_banco_temporario(self):
        """Banco SQLite novo para a rodada: a base começa vazia e nada vai para o db.sqlite3."""
        arquivo = Path(tempfile.mkdtemp()) / "eval.sqlite3"
        connection.settings_dict["TEST"]["NAME"] = str(arquivo)
        nome = connection.creation.create_test_db(verbosity=0, autoclobber=True)
        Estudante_Estado.objects.get_or_create(nome=Estudante_Estado.NEUTRO)
        assert Estudante.objects.count() == 0
        return nome

    @staticmethod
    def _ja_feitos(resultados):
        if not resultados.exists():
            return set()
        return {(linha["prompt_id"], linha["rep"]) for linha in map(json.loads, resultados.read_text().splitlines())}

    def _conferir_harness(self, aprovar):
        digest = hashlib.sha256()
        for relativo in ARQUIVOS_DO_HARNESS:
            digest.update(relativo.encode() + b"\0" + (BASE / relativo).read_bytes())
        atual = digest.hexdigest()
        aprovacao = FLUXO / "harness_aprovado.json"
        if aprovar:
            FLUXO.mkdir(parents=True, exist_ok=True)
            aprovacao.write_text(json.dumps({"sha256": atual, "arquivos": ARQUIVOS_DO_HARNESS}, indent=2))
            self.stdout.write("Versão atual do executor aprovada.")
            return
        if not aprovacao.exists() or json.loads(aprovacao.read_text())["sha256"] != atual:
            raise CommandError(
                "O executor, o corretor ou os casos mudaram desde a última aprovação. "
                "Revise as mudanças e rode de novo com --approve-harness."
            )

    @staticmethod
    def _escrever_estado():
        estado = {
            "metrics": [{"id": m, "label": avaliacao.ROTULOS[m], "kind": "binary"} for m in avaliacao.TODAS],
            "perf_fields": [
                {"id": "cost_usd", "label": "Custo", "unit": "$"},
                {"id": "in_tokens", "label": "Tokens ent."},
                {"id": "out_tokens", "label": "Tokens saída"},
                {"id": "tool_calls", "label": "Buscas"},
                {"id": "latency_s", "label": "Tempo", "unit": "s"},
                {"id": "palavras", "label": "Palavras"},
            ],
            "harness_paths": ARQUIVOS_DO_HARNESS,
        }
        (FLUXO / "_state.json").write_text(json.dumps(estado, ensure_ascii=False, indent=2))

    def _resumo(self, saida, duracao):
        linhas = (
            [json.loads(linha) for linha in (saida / "results.jsonl").read_text().splitlines()]
            if (saida / "results.jsonl").exists()
            else []
        )
        validas = [linha for linha in linhas if linha["status"] == "ok"]
        erros = len((saida / "errors.jsonl").read_text().splitlines()) if (saida / "errors.jsonl").exists() else 0
        if not validas:
            self.stdout.write(f"Nenhum caso corrigido ({erros} erros).")
            return
        n = len(validas)
        taxa = sum(linha["grade"]["aprovado"] for linha in validas) / n
        margem = 1.96 * math.sqrt(taxa * (1 - taxa) / n)
        self.stdout.write(
            f"\nAprovado: {taxa:.0%} ± {margem:.0%} ({n} tentativas corrigidas, {erros} erros, "
            f"{len(linhas) - n} truncadas) em {duracao / 60:.1f} min"
        )
        for criterio in avaliacao.TODAS[1:]:
            notas = [linha["grade"][criterio] for linha in validas if criterio in linha["grade"]]
            if notas:
                self.stdout.write(f"  {avaliacao.ROTULOS[criterio]:<15} {sum(notas) / len(notas):.0%} ({len(notas)})")


def _uso(usage):
    return {
        k: getattr(usage, k, 0) or 0
        for k in ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
    }
