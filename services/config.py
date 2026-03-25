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
    mem0_path: str = os.getenv("ARN_MEM0_PATH", "./config/mem0.json")
    mem0_user_id: str = os.getenv("ARN_MEM0_USER_ID", "default")
    artifacts_dir: str = os.getenv("ARN_ARTIFACTS_DIR", "./artifacts")

    langfuse_enabled: bool = os.getenv("ARN_LANGFUSE_ENABLED", "false").lower() == "true"
    mem0_enabled: bool = os.getenv("ARN_MEM0_ENABLED", "false").lower() == "true"
    use_real_embeddings: bool = os.getenv("ARN_USE_REAL_EMBEDDINGS", "false").lower() == "true"
    embed_model: str = os.getenv("ARN_EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")


settings = Settings()
