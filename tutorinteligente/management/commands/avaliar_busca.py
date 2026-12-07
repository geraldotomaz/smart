"""Eval da busca nos materiais (grátis, sem API): python manage.py avaliar_busca

Para cada pergunta de evals/busca/casos.json, verifica se o trecho certo
aparece em 1º lugar (recall@1) e entre os 3 primeiros (recall@3), comparando:
- palavras-chave: a busca da fase 2 (conta palavras presentes);
- BM25; semântica (embeddings locais); híbrida (BM25 + semântica, RRF).

Corpus: evals/busca/*.md|txt e os materiais de evals/tutor/materiais/.
Com --contexto, gera antes as frases de contexto com o Claude Haiku (custa
centavos) e as guarda em evals/busca/contextos.json; as próximas rodadas
reutilizam o arquivo sem custo.
"""

import json
from pathlib import Path
from types import SimpleNamespace

import anthropic
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from tutorinteligente import busca, contexto, embeddings, materiais
from tutorinteligente.agentes.dominio import palavras_chave
from tutorinteligente.models import normalizar

BASE = Path(settings.BASE_DIR) / "evals"
CONTEXTOS = BASE / "busca" / "contextos.json"


def _espaco(texto):
    return " ".join(texto.split())


class Command(BaseCommand):
    help = "Mede recall@1 e recall@3 da busca nos materiais (sem custo)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--contexto",
            action="store_true",
            help="Usa frases de contexto (gera com o Claude Haiku se ainda não existirem; custa).",
        )

    def handle(self, *args, **opcoes):
        arquivos = sorted(
            a
            for a in [
                *(BASE / "busca").glob("*.md"),
                *(BASE / "busca").glob("*.txt"),
                *(BASE / "tutor" / "materiais").iterdir(),
            ]
            if not a.name.startswith("README")
        )
        trechos = []
        for arquivo in arquivos:
            for pagina in materiais._trechos_texto(arquivo.read_bytes()):
                for texto in busca.dividir_em_trechos(pagina):
                    trechos.append(
                        SimpleNamespace(
                            id=f"{arquivo.name}#{len(trechos)}",
                            arquivo=arquivo.name,
                            pagina=pagina,
                            texto=texto,
                            contexto="",
                            embedding=None,
                            modelo_embedding="",
                        )
                    )
        casos = json.loads((BASE / "busca" / "casos.json").read_text())

        if opcoes["contexto"]:
            self._contextos(trechos)
        for t in trechos:
            t.texto_indexado = f"{t.contexto}\n\n{t.texto}" if t.contexto else t.texto
            t.tokens = " ".join(busca.tokenizar(t.texto_indexado))
        vetores = embeddings.vetorizar_passagens([t.texto_indexado for t in trechos])
        if vetores:
            for t, v in zip(trechos, vetores, strict=True):
                t.embedding, t.modelo_embedding = v, settings.STI_EMBEDDINGS_MODELO

        certos = {}
        for caso in casos:
            alvo = [i for i, t in enumerate(trechos) if _espaco(caso["trecho"]) in _espaco(t.texto)]
            if len(alvo) != 1:
                raise CommandError(f"{caso['id']}: o trecho esperado aparece em {len(alvo)} trechos do corpus.")
            certos[caso["id"]] = alvo[0]

        metodos = {
            "palavras-chave (fase 2)": lambda c: self._palavras_chave(trechos, c),
            "BM25": lambda c: busca.ranquear(trechos, c, 3, "bm25"),
        }
        if vetores:
            metodos["semântica"] = lambda c: busca.ranquear(trechos, c, 3, "semantica")
            metodos["híbrida"] = lambda c: busca.ranquear(trechos, c, 3, "hibrida")
        else:
            self.stdout.write("Embeddings indisponíveis: medindo só palavras-chave e BM25.")

        rotulo = " + contexto" if opcoes["contexto"] else ""
        self.stdout.write(
            f"{len(trechos)} trechos, {len(casos)} perguntas{rotulo} "
            f"| modelo: {settings.STI_EMBEDDINGS_MODELO if vetores else '-'}\n"
        )
        self.stdout.write(f"{'método':<26}{'recall@1':>9}{'recall@3':>9}   paráfrase@3  palavra@3   erros (@3)")
        for nome, metodo in metodos.items():
            r1 = r3 = 0
            por_tipo, erros = {}, []
            for caso in casos:
                ranking = metodo(caso["pergunta"])[:3]
                acertou = certos[caso["id"]] in ranking
                r1 += bool(ranking) and ranking[0] == certos[caso["id"]]
                r3 += acertou
                por_tipo.setdefault(caso["tipo"], []).append(acertou)
                if not acertou:
                    erros.append(caso["id"])
            n = len(casos)
            tipo = {k: f"{sum(v)}/{len(v)}" for k, v in por_tipo.items()}
            self.stdout.write(
                f"{nome:<26}{r1 / n:>9.0%}{r3 / n:>9.0%}   {tipo.get('parafrase', '-'):>11}"
                f"  {tipo.get('palavra', '-'):>9}   {', '.join(erros) or '-'}"
            )

    @staticmethod
    def _palavras_chave(trechos, consulta):
        """A busca da fase 2: conta quantas palavras da pergunta aparecem no trecho."""
        termos = [normalizar(t) for t in palavras_chave(consulta)]
        if not termos:
            return []
        textos = [normalizar(t.texto) for t in trechos]

        def nota(i):
            return sum(t in textos[i] for t in termos), sum(textos[i].count(t) for t in termos)

        minimo = max(1, (len(termos) + 1) // 2)
        return sorted((i for i in range(len(trechos)) if nota(i)[0] >= minimo), key=nota, reverse=True)

    def _contextos(self, trechos):
        salvos = json.loads(CONTEXTOS.read_text()) if CONTEXTOS.exists() else {}
        faltam = [t for t in trechos if _espaco(t.texto) not in salvos]
        if faltam:
            client, uso = (
                anthropic.Anthropic(timeout=60, max_retries=3),
                {
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "cache_read_input_tokens": 0,
                    "cache_creation_input_tokens": 0,
                    "chamadas": 0,
                    "falhas": 0,
                },
            )
            for arquivo in {t.arquivo for t in faltam}:
                doc = [t for t in trechos if t.arquivo == arquivo]
                documento = "\n\n".join(dict.fromkeys(t.pagina for t in doc))
                pendentes = [t for t in doc if t in faltam]
                for t in pendentes:
                    salvos[_espaco(t.texto)] = contexto._um(client, documento, t, uso)
            CONTEXTOS.write_text(json.dumps(salvos, ensure_ascii=False, indent=2))
            self.stdout.write(
                f"Contextos gerados: {uso['chamadas']} chamadas, {uso['falhas']} falhas, "
                f"cache lido {uso['cache_read_input_tokens']} tokens"
            )
        for t in trechos:
            t.contexto = salvos.get(_espaco(t.texto), "")
