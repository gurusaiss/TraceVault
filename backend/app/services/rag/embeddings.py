from __future__ import annotations

import hashlib
import logging
import math
import re
from typing import Optional

import httpx
import numpy as np

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9\-_./\"']*")
_DIM = 384

_STOPWORDS = frozenset(
    {
        "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of", "with",
        "by", "from", "as", "is", "are", "was", "were", "be", "been", "being", "have", "has",
        "had", "do", "does", "did", "will", "would", "shall", "should", "can", "could", "may",
        "might", "that", "this", "these", "those", "it", "its", "what", "which", "who", "where",
        "when", "why", "how", "about", "into", "over", "after", "before", "between", "under",
    }
)


def _local_hash_embed(texts: list[str], dim: int = _DIM) -> list[np.ndarray]:
    """Deterministic zero-key signed feature-hashing + char-ngram dense embedding (L2 normalized).

    Works completely offline with zero external dependencies and gives strong lexical +
    subword similarity for technical terminology, tags, and engineering codes.
    """
    vectors: list[np.ndarray] = []
    for raw in texts:
        vec = np.zeros(dim, dtype=np.float32)
        lower = raw.lower()
        tokens = [t for t in _TOKEN_RE.findall(lower) if len(t) > 1 and t not in _STOPWORDS]
        if not tokens:
            vectors.append(vec)
            continue

        tf: dict[str, float] = {}
        for tok in tokens:
            tf[tok] = tf.get(tok, 0.0) + 1.0
            # Bigram-ish / prefix subword for morphological resilience (e.g. discharge / discharging)
            if len(tok) >= 6:
                stem = tok[:5]
                tf[f"__s:{stem}"] = tf.get(f"__s:{stem}", 0.0) + 0.35

        # Adjacent word bigrams for phrase similarity
        for i in range(len(tokens) - 1):
            bg = f"{tokens[i]}_{tokens[i+1]}"
            tf[f"__b:{bg}"] = tf.get(f"__b:{bg}", 0.0) + 0.45

        for feat, count in tf.items():
            weight = 1.0 + math.log(count)
            h = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(h[:4], "little") % dim
            sign = 1.0 if (h[4] & 1) == 0 else -1.0
            vec[idx] += sign * weight

        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        vectors.append(vec)
    return vectors


_st_model_cache = None


def _get_st_model(model_name: str):
    global _st_model_cache
    if _st_model_cache is None:
        from sentence_transformers import SentenceTransformer
        _st_model_cache = SentenceTransformer(model_name)
    return _st_model_cache


def active_embedding_info() -> tuple[str, str]:
    settings = get_settings()
    prov = settings.EMBEDDING_PROVIDER.lower()
    if prov == "gemini" and settings.GEMINI_API_KEY:
        return "gemini", settings.GEMINI_EMBEDDING_MODEL
    if prov == "ollama":
        return "ollama", settings.EMBEDDING_MODEL
    if prov == "sentence-transformers":
        return "sentence-transformers", settings.ST_EMBEDDING_MODEL
    return "local", "local-tfidf-hash-384"


def embed_texts(texts: list[str]) -> tuple[list[np.ndarray], str]:
    """Generate L2-normalized dense embeddings using the configured provider with safe fallback."""
    if not texts:
        return [], active_embedding_info()[1]

    settings = get_settings()
    provider, model_name = active_embedding_info()

    if provider == "gemini":
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:batchEmbedContents"
            reqs = [
                {"model": f"models/{model_name}", "content": {"parts": [{"text": t[:6000]}]}}
                for t in texts
            ]
            with httpx.Client(timeout=30.0) as client:
                vecs: list[np.ndarray] = []
                for i in range(0, len(reqs), 50):
                    resp = client.post(url, params={"key": settings.GEMINI_API_KEY}, json={"requests": reqs[i : i + 50]})
                    resp.raise_for_status()
                    data = resp.json()
                    for item in data.get("embeddings", []):
                        arr = np.array(item["values"], dtype=np.float32)
                        n = float(np.linalg.norm(arr))
                        if n > 0:
                            arr /= n
                        vecs.append(arr)
            if len(vecs) == len(texts):
                return vecs, f"gemini:{model_name}"
        except Exception as exc:
            logger.warning("Gemini embedding failed, falling back to local embeddings: %s", exc)

    if provider == "sentence-transformers":
        try:
            model = _get_st_model(model_name)
            arr = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
            return [np.asarray(v, dtype=np.float32) for v in arr], f"st:{model_name}"
        except Exception as exc:
            logger.warning("Sentence-Transformers embedding failed, falling back to local: %s", exc)

    if provider == "ollama":
        try:
            vecs = []
            with httpx.Client(timeout=30.0) as client:
                for t in texts:
                    resp = client.post(
                        f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/embeddings",
                        json={"model": model_name, "prompt": t[:6000]},
                    )
                    resp.raise_for_status()
                    arr = np.array(resp.json()["embedding"], dtype=np.float32)
                    n = float(np.linalg.norm(arr))
                    if n > 0:
                        arr /= n
                    vecs.append(arr)
            return vecs, f"ollama:{model_name}"
        except Exception as exc:
            logger.warning("Ollama embedding failed, falling back to local: %s", exc)

    return _local_hash_embed(texts), "local-tfidf-hash-384"


def vec_to_bytes(vec: np.ndarray) -> bytes:
    return np.asarray(vec, dtype=np.float32).tobytes()


def bytes_to_vec(blob: Optional[bytes]) -> Optional[np.ndarray]:
    if not blob:
        return None
    return np.frombuffer(blob, dtype=np.float32)
