"""Embedding engine for semantic search."""

from __future__ import annotations

import hashlib
import json
import logging
import threading
from functools import lru_cache
from typing import Optional

import numpy as np

from memoryhub.config import settings

logger = logging.getLogger(__name__)

# Global embedding model instance (lazy loaded)
_model = None
_model_lock = threading.Lock()
_cache: dict[str, np.ndarray] = {}
_cache_order: list[str] = []


def _get_model():
    """Get or load the sentence transformer model."""
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                try:
                    from sentence_transformers import SentenceTransformer
                    logger.info(f"Loading embedding model: {settings.embedding_model}")
                    _model = SentenceTransformer(settings.embedding_model)
                    logger.info("Embedding model loaded successfully")
                except ImportError:
                    logger.warning(
                        "sentence-transformers not installed. "
                        "Install with: pip install memoryhub[all]"
                    )
                    return None
                except Exception as e:
                    logger.error(f"Failed to load embedding model: {e}")
                    return None
    return _model


def _cache_key(text: str) -> str:
    """Generate cache key for text."""
    return hashlib.md5(text.encode()).hexdigest()


def _add_to_cache(key: str, embedding: np.ndarray):
    """Add embedding to LRU cache."""
    global _cache, _cache_order
    if key in _cache:
        return
    if len(_cache) >= settings.embedding_cache_size:
        oldest = _cache_order.pop(0)
        del _cache[oldest]
    _cache[key] = embedding
    _cache_order.append(key)


def encode_text(text: str) -> Optional[np.ndarray]:
    """Encode a single text to embedding vector."""
    model = _get_model()
    if model is None:
        return None

    cache_key = _cache_key(text)
    if cache_key in _cache:
        return _cache[cache_key]

    try:
        embedding = model.encode(text, normalize_embeddings=True)
        _add_to_cache(cache_key, embedding)
        return embedding
    except Exception as e:
        logger.error(f"Embedding encoding failed: {e}")
        return None


def encode_batch(texts: list[str]) -> Optional[list[np.ndarray]]:
    """Encode multiple texts to embedding vectors."""
    model = _get_model()
    if model is None:
        return None

    # Check cache for each
    results = [None] * len(texts)
    to_encode = []
    to_encode_indices = []

    for i, text in enumerate(texts):
        cache_key = _cache_key(text)
        if cache_key in _cache:
            results[i] = _cache[cache_key]
        else:
            to_encode.append(text)
            to_encode_indices.append(i)

    if to_encode:
        try:
            embeddings = model.encode(
                to_encode,
                batch_size=settings.embedding_batch_size,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            for idx, embedding in zip(to_encode_indices, embeddings):
                results[idx] = embedding
                _add_to_cache(_cache_key(to_encode[to_encode_indices.index(idx)]), embedding)
        except Exception as e:
            logger.error(f"Batch embedding encoding failed: {e}")
            return None

    return results


def similarity(vec1: np.ndarray, vec2: np.ndarray) -> float:
    """Calculate cosine similarity between two vectors."""
    return float(np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2) + 1e-10))


def find_similar(
    query_embedding: np.ndarray,
    candidate_embeddings: dict[str, np.ndarray],
    top_k: int = 20,
    threshold: float = 0.3,
) -> list[tuple[str, float]]:
    """Find most similar embeddings to query.

    Returns:
        List of (id, similarity_score) tuples, sorted by score descending.
    """
    if not candidate_embeddings:
        return []

    scores = []
    for doc_id, emb in candidate_embeddings.items():
        sim = similarity(query_embedding, emb)
        if sim >= threshold:
            scores.append((doc_id, sim))

    scores.sort(key=lambda x: x[1], reverse=True)
    return scores[:top_k]


def embedding_to_json(embedding: np.ndarray) -> str:
    """Serialize embedding to JSON string."""
    return json.dumps(embedding.tolist())


def json_to_embedding(json_str: str) -> np.ndarray:
    """Deserialize embedding from JSON string."""
    return np.array(json.loads(json_str))


def is_available() -> bool:
    """Check if embedding model is available."""
    return _get_model() is not None


def get_model_info() -> dict:
    """Get information about the loaded model."""
    model = _get_model()
    if model is None:
        return {"available": False, "model": None, "dimension": None}
    return {
        "available": True,
        "model": settings.embedding_model,
        "dimension": settings.embedding_dim,
        "cache_size": len(_cache),
    }
