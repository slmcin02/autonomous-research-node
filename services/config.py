import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    data_dir: str = os.getenv("ARN_DATA_DIR", "./data")
    lance_path: str = os.getenv("ARN_LANCE_PATH", "./data/lancedb")
    duckdb_path: str = os.getenv("ARN_DUCKDB_PATH", "./data/duckdb/analytics.duckdb")
    graph_path: str = os.getenv("ARN_GRAPH_PATH", "redis://localhost:6379/0")
    graph_backend: str = os.getenv("ARN_GRAPH_BACKEND", "auto")
    graphiti_url: str = os.getenv("ARN_GRAPHITI_URL", "")
    graphiti_api_key: str = os.getenv("ARN_GRAPHITI_API_KEY", "")
    graphiti_group_id: str = os.getenv("ARN_GRAPHITI_GROUP_ID", "default")
    graphiti_health_endpoint: str = os.getenv("ARN_GRAPHITI_HEALTH_ENDPOINT", "/health")
    graphiti_ready_endpoint: str = os.getenv("ARN_GRAPHITI_READY_ENDPOINT", "/ready")
    graphiti_edges_endpoint: str = os.getenv("ARN_GRAPHITI_EDGES_ENDPOINT", "/edges")
    graphiti_search_related_endpoint: str = os.getenv("ARN_GRAPHITI_SEARCH_RELATED_ENDPOINT", "/search/related")
    graphiti_strict_contract: bool = os.getenv("ARN_GRAPHITI_STRICT_CONTRACT", "false").lower() == "true"

    mem0_path: str = os.getenv("ARN_MEM0_PATH", "./data/mem0/memory.json")
    mem0_user_id: str = os.getenv("ARN_MEM0_USER_ID", "default")
    mem0_project: str = os.getenv("ARN_MEM0_PROJECT", "autonomous-research-node")
    mem0_enabled: bool = os.getenv("ARN_MEM0_ENABLED", "false").lower() == "true"
    mem0_strict_startup: bool = os.getenv("ARN_MEM0_STRICT_STARTUP", "false").lower() == "true"
    mem0_config_json: str = os.getenv("ARN_MEM0_CONFIG_JSON", "")

    artifacts_dir: str = os.getenv("ARN_ARTIFACTS_DIR", "./artifacts")
    langfuse_enabled: bool = os.getenv("ARN_LANGFUSE_ENABLED", "false").lower() == "true"

    use_real_embeddings: bool = os.getenv("ARN_USE_REAL_EMBEDDINGS", "true").lower() == "true"
    embed_provider: str = os.getenv("ARN_EMBED_PROVIDER", "sentence_transformers")
    embed_model: str = os.getenv("ARN_EMBED_MODEL", "sentence-transformers/all-mpnet-base-v2")
    openai_embed_model: str = os.getenv("ARN_OPENAI_EMBED_MODEL", "text-embedding-3-large")
    fallback_embed_dim: int = int(os.getenv("ARN_FALLBACK_EMBED_DIM", "64"))

    use_real_rerank: bool = os.getenv("ARN_USE_REAL_RERANK", "true").lower() == "true"
    rerank_model: str = os.getenv("ARN_RERANK_MODEL", "cross-encoder/ms-marco-MiniLM-L-12-v2")
    rerank_min_lexical_score: float = float(os.getenv("ARN_RERANK_MIN_LEXICAL_SCORE", "0.15"))


settings = Settings()
