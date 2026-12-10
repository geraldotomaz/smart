"""Local embeddings with fastembed (optional).

The model runs on the computer, with no key and no per-use cost; it is downloaded from Hugging Face on first use
and kept in SMART_EMBEDDINGS_CACHE. If fastembed isn't installed, or the model can't be loaded, every function
returns None/[] and search goes on with BM25 only.
"""

import logging
import threading

from django.conf import settings

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_models = {}
_unavailable = set()


def _model():
    name = settings.SMART_EMBEDDINGS_MODEL
    if not settings.SMART_SEMANTIC_SEARCH or not name or name in _unavailable:
        return None
    with _lock:
        if name not in _models:
            try:
                from fastembed import TextEmbedding

                _models[name] = TextEmbedding(name, cache_dir=str(settings.SMART_EMBEDDINGS_CACHE))
            except Exception as error:  # no fastembed, no network on first use, invalid model...
                logger.warning("Semantic search unavailable (%s): %r. Using BM25 only.", name, error)
                _unavailable.add(name)
                return None
        return _models[name]


def available():
    return _model() is not None


def _prefix(kind):
    # E5 models were trained with these prefixes; the others don't use them.
    return f"{kind}: " if "e5" in settings.SMART_EMBEDDINGS_MODEL.lower() else ""


def embed_passages(texts):
    """A list of bytes (normalized float32), or None if unavailable."""
    model = _model()
    if model is None or not texts:
        return None
    import numpy as np

    vectors = np.array(list(model.embed([_prefix("passage") + t for t in texts])), dtype=np.float32)
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True) + 1e-12
    return [v.tobytes() for v in vectors]


def ranking(chunks, query, minimum=None):
    """Indices of the chunks by similarity to the query (only vectors from the current model)."""
    model = _model()
    if model is None:
        return []
    import numpy as np

    name = settings.SMART_EMBEDDINGS_MODEL
    valid = [i for i, c in enumerate(chunks) if c.embedding and c.embedding_model == name]
    if not valid:
        return []
    q = np.array(next(iter(model.embed([_prefix("query") + query]))), dtype=np.float32)
    q /= np.linalg.norm(q) + 1e-12
    matrix = np.stack([np.frombuffer(bytes(chunks[i].embedding), dtype=np.float32) for i in valid])
    scores = matrix @ q
    minimum = settings.SMART_MIN_SIMILARITY if minimum is None else minimum
    order = np.argsort(-scores)
    return [valid[j] for j in order if scores[j] >= minimum]


def index(chunks):
    """Computes and stores the embeddings of the chunks (MaterialChunk objects). Returns how many."""
    vectors = embed_passages([c.indexed_text for c in chunks])
    if vectors is None:
        return 0
    for chunk, vector in zip(chunks, vectors, strict=True):
        chunk.embedding = vector
        chunk.embedding_model = settings.SMART_EMBEDDINGS_MODEL
        chunk.save(update_fields=["embedding", "embedding_model", "tokens"])
    return len(chunks)
