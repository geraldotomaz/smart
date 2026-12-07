"""Busca híbrida nos materiais do aluno (fase 3).

- BM25: palavras-chave com pesos (termos raros valem mais; trechos longos não
  são favorecidos só por serem longos).
- Embeddings (opcional, locais): encontram o trecho pelo sentido, mesmo sem
  palavras em comum ("como o gelo vira água?" -> fusão).
- As duas listas são combinadas por Reciprocal Rank Fusion (RRF).

As funções trabalham com qualquer objeto que tenha `tokens` (str) e, para a
busca semântica, `embedding` (bytes) e `modelo_embedding` (str): assim o eval
de busca roda sem banco de dados.
"""

import math
import re
from collections import Counter

from tutorinteligente.models import normalizar

TAMANHO_TRECHO = 600  # cerca de um parágrafo
RAIZ = 6  # palavras longas são cortadas no 6º caractere: "infiltração" ~ "infiltrar"
K_RRF = 60


def _stopwords():
    from tutorinteligente.agentes.dominio import STOPWORDS

    return {normalizar(p) for p in STOPWORDS}


_STOP = None


def tokenizar(texto):
    global _STOP
    if _STOP is None:
        _STOP = _stopwords()
    palavras = re.findall(r"\w+", normalizar(texto))
    return [p[:RAIZ] for p in palavras if len(p) > 1 and p not in _STOP and not p.isdigit()]


def dividir_em_trechos(texto, tamanho=TAMANHO_TRECHO):
    """Divide nos limites de parágrafo e, se preciso, de frase."""
    partes = []
    for paragrafo in re.split(r"\n\s*\n", texto):
        paragrafo = paragrafo.strip()
        if len(paragrafo) <= tamanho:
            partes.append(paragrafo)
        else:
            partes.extend(re.split(r"(?<=[.!?;])\s+", paragrafo))
    trechos, atual = [], ""
    for parte in filter(None, partes):
        if atual and len(atual) + len(parte) + 1 > tamanho:
            trechos.append(atual)
            atual = ""
        atual = f"{atual}\n{parte}" if atual else parte
        while len(atual) > tamanho * 1.5:  # frase enorme, sem pontuação
            trechos.append(atual[:tamanho])
            atual = atual[tamanho:]
    if atual:
        trechos.append(atual)
    return trechos


def bm25(consulta, documentos, k1=1.5, b=0.75):
    """Pontuação BM25 de cada documento (lista de listas de tokens)."""
    termos = set(consulta)
    n = len(documentos)
    if not n or not termos:
        return [0.0] * n
    media = sum(len(d) for d in documentos) / n or 1
    frequencia = Counter(t for d in documentos for t in set(d) if t in termos)
    idf = {t: math.log(1 + (n - frequencia[t] + 0.5) / (frequencia[t] + 0.5)) for t in termos}
    notas = []
    for doc in documentos:
        contagem = Counter(doc)
        nota = 0.0
        for t in termos:
            if contagem[t]:
                tf = contagem[t]
                nota += idf[t] * tf * (k1 + 1) / (tf + k1 * (1 - b + b * len(doc) / media))
        notas.append(nota)
    return notas


def ranking_bm25(trechos, consulta):
    notas = bm25(tokenizar(consulta), [t.tokens.split() for t in trechos])
    return [i for i in sorted(range(len(trechos)), key=lambda i: -notas[i]) if notas[i] > 0]


def ranking_semantico(trechos, consulta, minimo=None):
    from tutorinteligente import embeddings

    return embeddings.ranking(trechos, consulta, minimo)


def fundir(*rankings, k=K_RRF):
    """Reciprocal Rank Fusion: soma 1/(k + posição) de cada lista."""
    pontos = Counter()
    for ranking in rankings:
        for posicao, indice in enumerate(ranking):
            pontos[indice] += 1 / (k + posicao + 1)
    return [i for i, _ in pontos.most_common()]


def ranquear(trechos, consulta, limite=5, metodo="hibrida"):
    """Índices dos melhores trechos. metodo: 'bm25', 'semantica' ou 'hibrida'."""
    trechos = list(trechos)
    rankings = []
    if metodo in ("bm25", "hibrida"):
        rankings.append(ranking_bm25(trechos, consulta))
    if metodo in ("semantica", "hibrida"):
        rankings.append(ranking_semantico(trechos, consulta))
    return fundir(*rankings)[:limite]
