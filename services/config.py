from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    # Storage/layout
    data_dir: str
    lance_path: str
    duckdb_path: str
    graph_path: str
    mem0_path: str
    artifacts_dir: str

    # Retrieval + embeddings + rerank
    use_real_embeddings: bool
    embed_provider: str
    embed_model: str
    openai_embed_model: str
    fallback_embed_dim: int
    use_real_rerank: bool
    rerank_model: str
    rerank_min_lexical_score: float

    # Graph settings
    graph_backend: str
    graphiti_url: str
    graphiti_api_key: str
    graphiti_group_id: str
    graphiti_health_endpoint: str
    graphiti_ready_endpoint: str
    graphiti_edges_endpoint: str
    graphiti_search_related_endpoint: str
    graphiti_strict_contract: bool

    # Memory settings
    mem0_enabled: bool
    mem0_config_json: str
    mem0_strict_startup: bool
    mem0_project: str
    mem0_user_id: str

    # Observability settings
    langfuse_enabled: bool

    # Validation expectations
    validate_real_requires_langfuse: bool
    validate_real_requires_mem0: bool
    validate_real_requires_graph: bool
    validate_real_requires_retrieval: bool

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            data_dir=os.getenv("ARN_DATA_DIR", "./data"),
            lance_path=os.getenv("ARN_LANCE_PATH", "./data/lancedb"),
            duckdb_path=os.getenv("ARN_DUCKDB_PATH", "./data/duckdb/analytics.duckdb"),
            graph_path=os.getenv("ARN_GRAPH_PATH", "redis://localhost:6379/0"),
            mem0_path=os.getenv("ARN_MEM0_PATH", "./config/mem0.json"),
            artifacts_dir=os.getenv("ARN_ARTIFACTS_DIR", "./artifacts"),
            use_real_embeddings=_as_bool(os.getenv("ARN_USE_REAL_EMBEDDINGS"), True),
            embed_provider=os.getenv("ARN_EMBED_PROVIDER", "sentence_transformers").strip().lower(),
            embed_model=os.getenv("ARN_EMBED_MODEL", "sentence-transformers/all-mpnet-base-v2"),
            openai_embed_model=os.getenv("ARN_OPENAI_EMBED_MODEL", "text-embedding-3-large"),
            fallback_embed_dim=int(os.getenv("ARN_FALLBACK_EMBED_DIM", "64")),
            use_real_rerank=_as_bool(os.getenv("ARN_USE_REAL_RERANK"), True),
            rerank_model=os.getenv("ARN_RERANK_MODEL", "cross-encoder/ms-marco-MiniLM-L-12-v2"),
            rerank_min_lexical_score=float(os.getenv("ARN_RERANK_MIN_LEXICAL_SCORE", "0.15")),
            graph_backend=os.getenv("ARN_GRAPH_BACKEND", "auto").strip().lower(),
            graphiti_url=os.getenv("ARN_GRAPHITI_URL", "").strip(),
            graphiti_api_key=os.getenv("ARN_GRAPHITI_API_KEY", "").strip(),
            graphiti_group_id=os.getenv("ARN_GRAPHITI_GROUP_ID", "default"),
            graphiti_health_endpoint=os.getenv("ARN_GRAPHITI_HEALTH_ENDPOINT", "/health"),
            graphiti_ready_endpoint=os.getenv("ARN_GRAPHITI_READY_ENDPOINT", "/ready"),
            graphiti_edges_endpoint=os.getenv("ARN_GRAPHITI_EDGES_ENDPOINT", "/edges"),
            graphiti_search_related_endpoint=os.getenv("ARN_GRAPHITI_SEARCH_RELATED_ENDPOINT", "/search/related"),
            graphiti_strict_contract=_as_bool(os.getenv("ARN_GRAPHITI_STRICT_CONTRACT"), False),
            mem0_enabled=_as_bool(os.getenv("ARN_MEM0_ENABLED"), False),
            mem0_config_json=os.getenv("ARN_MEM0_CONFIG_JSON", "").strip(),
            mem0_strict_startup=_as_bool(os.getenv("ARN_MEM0_STRICT_STARTUP"), False),
            mem0_project=os.getenv("ARN_MEM0_PROJECT", "autonomous-research-node"),
            mem0_user_id=os.getenv("ARN_MEM0_USER_ID", "default"),
            langfuse_enabled=_as_bool(os.getenv("ARN_LANGFUSE_ENABLED"), False),
            validate_real_requires_langfuse=_as_bool(os.getenv("ARN_VALIDATE_REAL_REQUIRE_LANGFUSE"), True),
            validate_real_requires_mem0=_as_bool(os.getenv("ARN_VALIDATE_REAL_REQUIRE_MEM0"), True),
            validate_real_requires_graph=_as_bool(os.getenv("ARN_VALIDATE_REAL_REQUIRE_GRAPH"), True),
            validate_real_requires_retrieval=_as_bool(os.getenv("ARN_VALIDATE_REAL_REQUIRE_RETRIEVAL"), True),
        )

    def validate_graph_backend_selection(self) -> tuple[bool, str]:
        allowed = {"auto", "falkor", "graphiti"}
        if self.graph_backend not in allowed:
            return False, f"ARN_GRAPH_BACKEND must be one of {sorted(allowed)}"
        if self.graph_backend == "falkor" and not self.graph_path.startswith(("redis://", "rediss://")):
            return False, "ARN_GRAPH_BACKEND=falkor requires ARN_GRAPH_PATH to be redis:// or rediss://"
        if self.graph_backend == "graphiti" and not (self.graphiti_url or self.graph_path.startswith(("http://", "https://", "graphiti://"))):
            return False, "ARN_GRAPH_BACKEND=graphiti requires ARN_GRAPHITI_URL (or HTTP ARN_GRAPH_PATH)"
        return True, "ok"

    def validate_graphiti_runtime_contract(self) -> tuple[bool, str]:
        if self.graph_backend not in {"auto", "graphiti"}:
            return True, "graphiti not selected"
        endpoints = {
            "health": self.graphiti_health_endpoint,
            "ready": self.graphiti_ready_endpoint,
            "edges": self.graphiti_edges_endpoint,
            "search_related": self.graphiti_search_related_endpoint,
        }
        for name, endpoint in endpoints.items():
            if not endpoint.startswith("/"):
                return False, f"ARN_GRAPHITI_{name.upper()}_ENDPOINT must begin with '/'"
        return True, "ok"

    def validate_mem0_strict_startup(self) -> tuple[bool, str]:
        if not self.mem0_enabled:
            return True, "mem0 disabled"
        has_json = bool(self.mem0_config_json)
        has_path = self.mem0_path.endswith(".json") and Path(self.mem0_path).exists()
        if self.mem0_strict_startup and not (has_json or has_path):
            return False, "ARN_MEM0_STRICT_STARTUP=true requires ARN_MEM0_CONFIG_JSON or a readable ARN_MEM0_PATH JSON file"
        return True, "ok"

    def validate_embedding_provider_selection(self) -> tuple[bool, str]:
        allowed = {"sentence_transformers", "openai", "text-embedding-3-large", "text-embedding-3-small"}
        if self.embed_provider not in allowed:
            return False, f"ARN_EMBED_PROVIDER must be one of {sorted(allowed)}"
        if self.embed_provider.startswith("text-embedding") and not self.use_real_embeddings:
            return False, "OpenAI embedding selection requires ARN_USE_REAL_EMBEDDINGS=true"
        return True, "ok"

    def validate_rerank_settings(self) -> tuple[bool, str]:
        if not 0.0 <= self.rerank_min_lexical_score <= 1.0:
            return False, "ARN_RERANK_MIN_LEXICAL_SCORE must be between 0.0 and 1.0"
        return True, "ok"

    def validate_langfuse_enablement(self) -> tuple[bool, str]:
        if not self.langfuse_enabled:
            return True, "langfuse disabled"
        missing = [name for name in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_HOST") if not os.getenv(name)]
        if missing:
            return False, f"ARN_LANGFUSE_ENABLED=true but missing {', '.join(missing)}"
        return True, "ok"

    def validate_real_expectations(self, plane_modes: dict[str, str]) -> tuple[bool, str]:
        required_real_planes: list[str] = []
        if self.validate_real_requires_retrieval:
            required_real_planes.append("retrieval")
        if self.validate_real_requires_graph:
            required_real_planes.append("graph")
        if self.validate_real_requires_mem0:
            required_real_planes.append("memory")
        if self.validate_real_requires_langfuse:
            required_real_planes.append("observability")

        missing = [plane for plane in required_real_planes if plane_modes.get(plane) != "real"]
        if missing:
            return False, f"validate-real requires real mode for: {', '.join(missing)}"
        return True, "ok"

    def plane_diagnostics(self) -> dict[str, dict[str, str | bool]]:
        graph_ok, graph_message = self.validate_graph_backend_selection()
        graphiti_ok, graphiti_message = self.validate_graphiti_runtime_contract()
        mem_ok, mem_message = self.validate_mem0_strict_startup()
        emb_ok, emb_message = self.validate_embedding_provider_selection()
        rerank_ok, rerank_message = self.validate_rerank_settings()
        obs_ok, obs_message = self.validate_langfuse_enablement()
        return {
            "retrieval": {
                "configured": self.use_real_embeddings,
                "embed_provider": self.embed_provider,
                "status": "ok" if emb_ok and rerank_ok else "invalid_config",
                "detail": f"{emb_message}; {rerank_message}",
            },
            "graph": {
                "backend": self.graph_backend,
                "status": "ok" if graph_ok and graphiti_ok else "invalid_config",
                "detail": f"{graph_message}; {graphiti_message}",
            },
            "memory": {
                "enabled": self.mem0_enabled,
                "status": "ok" if mem_ok else "invalid_config",
                "detail": mem_message,
            },
            "observability": {
                "enabled": self.langfuse_enabled,
                "status": "ok" if obs_ok else "invalid_config",
                "detail": obs_message,
            },
            "validate_real": {
                "enabled": True,
                "status": "ok",
                "detail": (
                    "requirements="
                    f"retrieval:{self.validate_real_requires_retrieval},"
                    f"graph:{self.validate_real_requires_graph},"
                    f"memory:{self.validate_real_requires_mem0},"
                    f"observability:{self.validate_real_requires_langfuse}"
                ),
            },
        }


def get_settings() -> Settings:
    return Settings.from_env()


settings = get_settings()
