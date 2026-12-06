"""Multilingual sentence embeddings (local, free), with a TF-IDF fallback if the model can't load."""
import logging
import threading

import numpy as np

from . import config

log = logging.getLogger(__name__)
_model = None
_lock = threading.Lock()
_failed = False


def _load():
    global _model, _failed
    if not config.EMBEDDINGS_ENABLED:
        _failed = True
    if _model is None and not _failed:
        with _lock:
            if _model is None and not _failed:
                try:
                    from sentence_transformers import SentenceTransformer
                    _model = SentenceTransformer(config.EMBED_MODEL)
                except Exception as e:  # noqa: BLE001
                    log.warning("could not load %s, using TF-IDF fallback: %s", config.EMBED_MODEL, e)
                    _failed = True
    return _model


def available() -> bool:
    return _load() is not None


def embed(texts: list[str]) -> np.ndarray:
    """Return L2-normalised embeddings (n, d)."""
    model = _load()
    if model is None:
        raise RuntimeError("embedding model unavailable")
    return np.asarray(model.encode(texts, normalize_embeddings=True, show_progress_bar=False), dtype=np.float32)


def tfidf_similarity(a: list[str], b: list[str]) -> np.ndarray:
    """Character n-gram TF-IDF cosine similarity matrix (keyword-style baseline)."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), lowercase=True).fit(a + b)
    return cosine_similarity(vec.transform(a), vec.transform(b))
