from services.config import get_settings
from services.observability.langfuse_client import LangfuseClient
from services.orchestrator.graph import OrchestratorGraph
from services.storage.duck import DuckDBClient
from services.storage.graphiti_client import GraphitiClient
from services.storage.lancedb_store import LanceDBStore
from services.storage.mem0_client import Mem0Client

settings = get_settings()
retrieval_store = LanceDBStore(settings.lance_path)
duck_client = DuckDBClient(settings.duckdb_path)
graph_client = GraphitiClient(settings.graph_path)
mem0_client = Mem0Client(settings.mem0_path)
tracer = LangfuseClient()
orchestrator = OrchestratorGraph(retrieval_store, duck_client, graph_client, mem0_client, tracer)

run_store: dict[str, dict] = {}
