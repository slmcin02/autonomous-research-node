import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    data_dir: str = os.getenv("ARN_DATA_DIR", "./data")
    lance_path: str = os.getenv("ARN_LANCE_PATH", "./data/lancedb")
    duckdb_path: str = os.getenv("ARN_DUCKDB_PATH", "./data/duckdb/analytics.duckdb")
    graph_path: str = os.getenv("ARN_GRAPH_PATH", "./data/graphiti/graph.json")
    mem0_path: str = os.getenv("ARN_MEM0_PATH", "./data/mem0/memory.json")
    artifacts_dir: str = os.getenv("ARN_ARTIFACTS_DIR", "./artifacts")
    langfuse_enabled: bool = os.getenv("ARN_LANGFUSE_ENABLED", "false").lower() == "true"


settings = Settings()
