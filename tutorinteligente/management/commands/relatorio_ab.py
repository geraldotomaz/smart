"""Relatório do experimento A/B (tutorinteligente/experimento.py).

  python manage.py relatorio_ab
  python manage.py relatorio_ab --prepos testes.csv --csv alunos.csv

- Unidade de análise: o aluno (as perguntas de um mesmo aluno não são
  independentes). Cada aluno conta no grupo sorteado, mesmo que alguma resposta
  tenha vindo de outro tutor por falha (análise por intenção de tratar); a
  coluna "contaminadas" mostra quanto isso aconteceu.
- Só entram alunos que aceitaram e continuam na pesquisa, e só interações
  depois do sorteio. Alunos podem apagar o histórico; isso reduz os dados.
- Desfecho principal: o ganho entre o pré-teste e o pós-teste aplicados pelo
  professor (--prepos, CSV com colunas codigo,pre,pos). Os desfechos de dentro
  do sistema são secundários. A avaliação do participante é gerada da pergunta e
  das fontes, não do texto do tutor (só entram as gerada_de="fontes"), mas as
  fontes dependem das buscas que cada tutor fez, e ela só aparece depois de um
  "Aprendi" (veja taxa_avaliacao_feita).
- O intervalo é de 95%, aproximação normal com variâncias diferentes (Welch);
  com poucos alunos por grupo, ele é só indicativo.
"""

import csv
import math
import statistics
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from tutorinteligente.models import Estudante, Interacao


def por_aluno(estudante):
    interacoes = list(
        estudante.interacoes.filter(criado_em__gte=estudante.grupo_atribuido_em).select_related("avaliacao")
    )
    com_resultado = [i for i in interacoes if i.resultado]
    aprendi = [i for i in interacoes if i.resultado == Interacao.APRENDI]
    avaliacoes = [
        i.avaliacao
        for i in interacoes
        if hasattr(i, "avaliacao")
        and i.avaliacao.respondida_em
        and i.avaliacao.perguntas
        and i.avaliacao.gerada_de == "fontes"
    ]
    return {
        "codigo": estudante.pesquisa_codigo,
        "grupo": estudante.grupo_experimento,
        "escolaridade": estudante.escolaridade,
        "interacoes": len(interacoes),
        "contaminadas": sum(1 for i in interacoes if i.tutor != estudante.grupo_experimento),
        "taxa_nao_aprendi": (
            sum(1 for i in com_resultado if i.resultado == Interacao.NAO_APRENDI) / len(com_resultado)
            if com_resultado
            else None
        ),
        "avaliacoes_feitas": len(avaliacoes),
        "taxa_avaliacao_feita": len(avaliacoes) / len(aprendi) if aprendi else None,
        "acerto_medio": (statistics.mean(a.acertos / len(a.perguntas) for a in avaliacoes) if avaliacoes else None),
    }


def diferenca(a, b):
    """Diferença das médias (b - a) e intervalo de 95% (Welch, aproximação normal)."""
    if len(a) < 2 or len(b) < 2:
        return None
    erro = math.sqrt(statistics.variance(a) / len(a) + statistics.variance(b) / len(b))
    d = statistics.mean(b) - statistics.mean(a)
    return d, d - 1.96 * erro, d + 1.96 * erro


class Command(BaseCommand):
    help = "Resume o experimento A/B por grupo (por aluno) e exporta os dados sem nomes."

    def add_arguments(self, parser):
        parser.add_argument("--prepos", help="CSV do professor com colunas codigo,pre,pos (notas dos testes)")
        parser.add_argument("--csv", help="Grava uma linha por aluno (sem nome) neste arquivo")

    def handle(self, *args, **opcoes):
        participantes = Estudante.objects.filter(pesquisa_consentimento=Estudante.ACEITOU).exclude(grupo_experimento="")
        linhas = [por_aluno(e) for e in participantes.order_by("pesquisa_codigo")]
        if not linhas:
            raise CommandError("Nenhum aluno participando da pesquisa.")

        if opcoes["prepos"]:
            testes = {}
            with Path(opcoes["prepos"]).open(newline="", encoding="utf-8") as arquivo:
                for linha in csv.DictReader(arquivo):
                    testes[linha["codigo"].strip().upper()] = (float(linha["pre"]), float(linha["pos"]))
            for linha in linhas:
                pre, pos = testes.get(linha["codigo"], (None, None))
                linha["pre"], linha["pos"] = pre, pos
                linha["ganho"] = pos - pre if pre is not None and pos is not None else None

        grupos = sorted({linha["grupo"] for linha in linhas})
        metricas = ["ganho"] if opcoes["prepos"] else []
        metricas += ["acerto_medio", "taxa_nao_aprendi", "taxa_avaliacao_feita", "interacoes"]
        self.stdout.write(f"Participantes: {len(linhas)} alunos")
        for grupo in grupos:
            do_grupo = [linha for linha in linhas if linha["grupo"] == grupo]
            total = sum(linha["interacoes"] for linha in do_grupo)
            contaminadas = sum(linha["contaminadas"] for linha in do_grupo)
            self.stdout.write(
                f"  {grupo}: {len(do_grupo)} alunos, {total} interações, "
                f"{contaminadas} respondidas por outro tutor ({100 * contaminadas / total if total else 0:.0f}%)"
            )

        self.stdout.write("\nMédia por aluno em cada grupo (n = alunos com o dado)")
        base = grupos[0]
        for metrica in metricas:
            valores = {
                g: [linha[metrica] for linha in linhas if linha["grupo"] == g and linha[metrica] is not None]
                for g in grupos
            }
            partes = [
                f"{g}: {statistics.mean(v):.3f} (n={len(v)})" if v else f"{g}: - (n=0)" for g, v in valores.items()
            ]
            rotulo = "PRINCIPAL " if metrica == "ganho" else ""
            self.stdout.write(f"  {rotulo}{metrica}: " + " | ".join(partes))
            for outro in grupos[1:]:
                resultado = diferenca(valores[base], valores[outro])
                if resultado:
                    d, baixo, alto = resultado
                    self.stdout.write(f"    {outro} - {base}: {d:+.3f} (IC 95%: {baixo:+.3f} a {alto:+.3f})")

        if opcoes["csv"]:
            campos = list(linhas[0].keys())
            with Path(opcoes["csv"]).open("w", newline="", encoding="utf-8") as arquivo:
                escritor = csv.DictWriter(arquivo, fieldnames=campos)
                escritor.writeheader()
                escritor.writerows(linhas)
            self.stdout.write(f"\n{len(linhas)} alunos gravados em {opcoes['csv']} (sem nomes).")
