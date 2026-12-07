"""Embeddings locais com fastembed (opcional).

O modelo roda no computador, sem chave e sem custo por uso; é baixado do
Hugging Face no primeiro uso e guardado em STI_EMBEDDINGS_CACHE. Se o
fastembed não estiver instalado, ou o modelo não puder ser carregado, todas as
funções devolvem None/[] e a busca segue só com o BM25.
"""

import logging
import threading

from django.conf import settings

logger = logging.getLogger(__name__)

_trava = threading.Lock()
_modelos = {}
_indisponivel = set()


def _modelo():
    nome = settings.STI_EMBEDDINGS_MODELO
    if not settings.STI_BUSCA_SEMANTICA or not nome or nome in _indisponivel:
        return None
    with _trava:
        if nome not in _modelos:
            try:
                from fastembed import TextEmbedding

                _modelos[nome] = TextEmbedding(nome, cache_dir=str(settings.STI_EMBEDDINGS_CACHE))
            except Exception as erro:  # sem fastembed, sem rede no primeiro uso, modelo inválido...
                logger.warning("Busca semântica indisponível (%s): %r. Usando só BM25.", nome, erro)
                _indisponivel.add(nome)
                return None
        return _modelos[nome]


def disponivel():
    return _modelo() is not None


def _prefixo(tipo):
    # Os modelos E5 foram treinados com estes prefixos; os demais não usam.
    return f"{tipo}: " if "e5" in settings.STI_EMBEDDINGS_MODELO.lower() else ""


def vetorizar_passagens(textos):
    """Lista de bytes (float32 normalizado) ou None se indisponível."""
    modelo = _modelo()
    if modelo is None or not textos:
        return None
    import numpy as np

    vetores = np.array(list(modelo.embed([_prefixo("passage") + t for t in textos])), dtype=np.float32)
    vetores /= np.linalg.norm(vetores, axis=1, keepdims=True) + 1e-12
    return [v.tobytes() for v in vetores]


def ranking(trechos, consulta, minimo=None):
    """Índices dos trechos por similaridade com a consulta (só vetores do modelo atual)."""
    modelo = _modelo()
    if modelo is None:
        return []
    import numpy as np

    nome = settings.STI_EMBEDDINGS_MODELO
    validos = [i for i, t in enumerate(trechos) if t.embedding and t.modelo_embedding == nome]
    if not validos:
        return []
    q = np.array(next(iter(modelo.embed([_prefixo("query") + consulta]))), dtype=np.float32)
    q /= np.linalg.norm(q) + 1e-12
    matriz = np.stack([np.frombuffer(bytes(trechos[i].embedding), dtype=np.float32) for i in validos])
    notas = matriz @ q
    minimo = settings.STI_SIMILARIDADE_MINIMA if minimo is None else minimo
    ordem = np.argsort(-notas)
    return [validos[j] for j in ordem if notas[j] >= minimo]


def indexar(trechos):
    """Calcula e grava os embeddings dos trechos (objetos TrechoMaterial). Devolve quantos."""
    vetores = vetorizar_passagens([t.texto_indexado for t in trechos])
    if vetores is None:
        return 0
    for trecho, vetor in zip(trechos, vetores, strict=True):
        trecho.embedding = vetor
        trecho.modelo_embedding = settings.STI_EMBEDDINGS_MODELO
        trecho.save(update_fields=["embedding", "modelo_embedding", "tokens"])
    return len(trechos)
