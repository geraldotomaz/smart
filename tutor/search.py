"""Hybrid search in the student's materials (phase 3).

- BM25: weighted keywords (rare terms count more; long chunks aren't favored just for being long).
- Embeddings (optional, local): find a chunk by meaning, even with no words in common
  ("como o gelo vira água?" -> melting).
- The two lists are combined with Reciprocal Rank Fusion (RRF).

The functions work with any object that has `tokens` (str) and, for semantic search, `embedding` (bytes)
and `embedding_model` (str): so the search eval runs without a database.
"""

import math
import re
from collections import Counter

from tutor.models import normalize

CHUNK_SIZE = 600  # about a paragraph
STEM = 6  # long words are cut at the 6th character: "infiltração" ~ "infiltrar"
K_RRF = 60


def _stopwords():
    from tutor.agents.domain import STOPWORDS

    return {normalize(w) for w in STOPWORDS}


_STOP = None


def tokenize(text):
    global _STOP
    if _STOP is None:
        _STOP = _stopwords()
    words = re.findall(r"\w+", normalize(text))
    return [w[:STEM] for w in words if len(w) > 1 and w not in _STOP and not w.isdigit()]


def split_into_chunks(text, size=CHUNK_SIZE):
    """Splits at paragraph boundaries and, if needed, at sentence boundaries."""
    parts = []
    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = paragraph.strip()
        if len(paragraph) <= size:
            parts.append(paragraph)
        else:
            parts.extend(re.split(r"(?<=[.!?;])\s+", paragraph))
    chunks, current = [], ""
    for part in filter(None, parts):
        if current and len(current) + len(part) + 1 > size:
            chunks.append(current)
            current = ""
        current = f"{current}\n{part}" if current else part
        while len(current) > size * 1.5:  # a huge sentence with no punctuation
            chunks.append(current[:size])
            current = current[size:]
    if current:
        chunks.append(current)
    return chunks


def bm25(query, documents, k1=1.5, b=0.75):
    """BM25 score of each document (a list of token lists)."""
    terms = set(query)
    n = len(documents)
    if not n or not terms:
        return [0.0] * n
    mean = sum(len(d) for d in documents) / n or 1
    frequency = Counter(t for d in documents for t in set(d) if t in terms)
    idf = {t: math.log(1 + (n - frequency[t] + 0.5) / (frequency[t] + 0.5)) for t in terms}
    scores = []
    for doc in documents:
        count = Counter(doc)
        score = 0.0
        for t in terms:
            if count[t]:
                tf = count[t]
                score += idf[t] * tf * (k1 + 1) / (tf + k1 * (1 - b + b * len(doc) / mean))
        scores.append(score)
    return scores


def bm25_ranking(chunks, query):
    scores = bm25(tokenize(query), [c.tokens.split() for c in chunks])
    return [i for i in sorted(range(len(chunks)), key=lambda i: -scores[i]) if scores[i] > 0]


def semantic_ranking(chunks, query, minimum=None):
    from tutor import embeddings

    return embeddings.ranking(chunks, query, minimum)


def fuse(*rankings, k=K_RRF):
    """Reciprocal Rank Fusion: adds 1/(k + position) from each list."""
    points = Counter()
    for ranking in rankings:
        for position, index in enumerate(ranking):
            points[index] += 1 / (k + position + 1)
    return [i for i, _ in points.most_common()]


def rank(chunks, query, limit=5, method="hybrid"):
    """Indices of the best chunks. method: 'bm25', 'semantic' or 'hybrid'."""
    chunks = list(chunks)
    rankings = []
    if method in ("bm25", "hybrid"):
        rankings.append(bm25_ranking(chunks, query))
    if method in ("semantic", "hybrid"):
        rankings.append(semantic_ranking(chunks, query))
    return fuse(*rankings)[:limit]
