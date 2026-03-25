import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    data_dir: str = os.getenv("ARN_DATA_DIR", "./data")
    lance_path: str = os.getenv("ARN_LANCE_PATH", "./data/lancedb")
    duckdb_path: str = os.getenv("ARN_DUCKDB_PATH", "./data/duckdb/analytics.duckdb")
    graph_path: str = os.getenv("ARN_GRAPH_PATH", "redis://localhost:6379/0")
    mem0_path: str = os.getenv("ARN_MEM0_PATH", "./config/mem0.json")
    artifacts_dir: str = os.getenv("ARN_ARTIFACTS_DIR", "./artifacts")

    langfuse_enabled: bool = os.getenv("ARN_LANGFUSE_ENABLED", "false").lower() == "true"
    mem0_enabled: bool = os.getenv("ARN_MEM0_ENABLED", "false").lower() == "true"
    use_real_embeddings: bool = os.getenv("ARN_USE_REAL_EMBEDDINGS", "false").lower() == "true"
    embed_model: str = os.getenv("ARN_EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")


settings = Settings()
