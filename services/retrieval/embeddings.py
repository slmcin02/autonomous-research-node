from __future__ import annotations

import hashlib
import os
from typing import Any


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
        provider = os.getenv("ARN_EMBED_PROVIDER", "sentence_transformers").lower()
        model_name = os.getenv("ARN_EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
        use_real = os.getenv("ARN_USE_REAL_EMBEDDINGS", "false").lower() == "true"

        if use_real:
            if provider in {"openai", "text-embedding-3-large", "text-embedding-3-small"}:
                openai_model = os.getenv("ARN_OPENAI_EMBED_MODEL", "text-embedding-3-large")
                try:
                    return OpenAIEmbeddingProvider(openai_model)
                except Exception:
                    pass
            try:
                return SentenceTransformerEmbeddingProvider(model_name)
            except Exception:
                pass

        return LocalHashEmbeddingProvider(dim=int(os.getenv("ARN_FALLBACK_EMBED_DIM", "64")))
