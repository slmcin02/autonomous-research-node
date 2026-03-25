from __future__ import annotations

import hashlib
from typing import Any

from services.config import get_settings


class EmbeddingProvider:
    mode: str = "unknown"
    provider: str = "unknown"

    def embed(self, text: str) -> list[float]:
        raise NotImplementedError


class SentenceTransformerEmbeddingProvider(EmbeddingProvider):
    mode = "real"
    provider = "sentence_transformers"

    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(model_name)

    def embed(self, text: str) -> list[float]:
        return [float(x) for x in self._model.encode(text)]


class OpenAIEmbeddingProvider(EmbeddingProvider):
    mode = "real"
    provider = "openai"

    def __init__(self, model_name: str):
        from openai import OpenAI

        self._client = OpenAI()
        self.model_name = model_name

    def embed(self, text: str) -> list[float]:
        response: Any = self._client.embeddings.create(model=self.model_name, input=text)
        return [float(x) for x in response.data[0].embedding]


class LocalHashEmbeddingProvider(EmbeddingProvider):
    """Fallback embedding provider for offline/dev mode."""

    mode = "fallback"
    provider = "local_hash"

    def __init__(self, dim: int = 64):
        self.dim = dim

    def embed(self, text: str) -> list[float]:
        raw = hashlib.blake2b(text.encode("utf-8"), digest_size=self.dim).digest()
        return [(byte / 255.0) for byte in raw]


class EmbeddingProviderFactory:
    @staticmethod
    def create() -> EmbeddingProvider:
        cfg = get_settings()

        if cfg.use_real_embeddings:
            if cfg.embed_provider in {"openai", "text-embedding-3-large", "text-embedding-3-small"}:
                try:
                    return OpenAIEmbeddingProvider(cfg.openai_embed_model)
                except Exception:
                    pass
            try:
                return SentenceTransformerEmbeddingProvider(cfg.embed_model)
            except Exception:
                pass

        return LocalHashEmbeddingProvider(dim=cfg.fallback_embed_dim)
