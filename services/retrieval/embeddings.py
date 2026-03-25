from __future__ import annotations

import hashlib
import os


class EmbeddingProvider:
    mode: str = "unknown"

    def embed(self, text: str) -> list[float]:
        raise NotImplementedError


class SentenceTransformerEmbeddingProvider(EmbeddingProvider):
    mode = "real"

    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(model_name)

    def embed(self, text: str) -> list[float]:
        return [float(x) for x in self._model.encode(text)]


class LocalHashEmbeddingProvider(EmbeddingProvider):
    """Fallback embedding provider for offline/dev mode."""

    mode = "fallback"

    def __init__(self, dim: int = 64):
        self.dim = dim

    def embed(self, text: str) -> list[float]:
        raw = hashlib.blake2b(text.encode("utf-8"), digest_size=self.dim).digest()
        return [(byte / 255.0) for byte in raw]


class EmbeddingProviderFactory:
    @staticmethod
    def create() -> EmbeddingProvider:
        model_name = os.getenv("ARN_EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
        use_real = os.getenv("ARN_USE_REAL_EMBEDDINGS", "false").lower() == "true"
        if use_real:
            try:
                return SentenceTransformerEmbeddingProvider(model_name)
            except Exception:
                pass
        return LocalHashEmbeddingProvider(dim=int(os.getenv("ARN_FALLBACK_EMBED_DIM", "64")))
