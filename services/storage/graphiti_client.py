from __future__ import annotations

import os
from dataclasses import dataclass

import httpx


class GraphAdapter:
    mode: str = "unknown"
    backend: str = "unknown"

    def add_edge(self, src: str, rel: str, dst: str, provenance: str) -> None:
        raise NotImplementedError

    def search_related(self, entity: str) -> list[dict]:
        raise NotImplementedError


def _cypher_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n").replace("\r", "\\r")
    return f"'{escaped}'"


class FalkorGraphAdapter(GraphAdapter):
    """Real graph backend adapter using FalkorDB/FalkorDBLite (RedisGraph protocol)."""

    mode = "real"
    backend = "falkor"

    def __init__(self, redis_url: str, graph_name: str = "arn_graph"):
        from redis import Redis

        self._redis = Redis.from_url(redis_url, decode_responses=True)
        self._redis.ping()
        self.graph_name = graph_name
        self._ensure_schema()

    def _query(self, cypher: str) -> list:
        result = self._redis.execute_command("GRAPH.QUERY", self.graph_name, cypher, "--compact")
        if isinstance(result, list) and result:
            return result[0] if isinstance(result[0], list) else []
        return []

    def _ensure_schema(self) -> None:
        self._query("CREATE INDEX FOR (n:Entity) ON (n.id)")

    def add_edge(self, src: str, rel: str, dst: str, provenance: str) -> None:
        safe_rel = "".join(c if c.isalnum() else "_" for c in rel.upper())
        cypher = (
            f"MERGE (s:Entity {{id: {_cypher_quote(src)}}}) "
            f"MERGE (d:Entity {{id: {_cypher_quote(dst)}}}) "
            f"MERGE (s)-[r:{safe_rel}]->(d) "
            f"SET r.provenance = {_cypher_quote(provenance)}, r.updated_at = timestamp()"
        )
        self._query(cypher)

    def search_related(self, entity: str) -> list[dict]:
        cypher = (
            "MATCH (s:Entity)-[r]->(d:Entity) "
            f"WHERE s.id = {_cypher_quote(entity)} OR d.id = {_cypher_quote(entity)} "
            "RETURN s.id, type(r), d.id, r.provenance"
        )
        rows = self._query(cypher)
        related: list[dict] = []
        for row in rows:
            values = row[0] if isinstance(row, list) and row else row
            if not isinstance(values, list) or len(values) < 4:
                continue
            related.append({"src": values[0], "rel": values[1], "dst": values[2], "provenance": values[3]})
        return related


class GraphitiRuntimeAdapter(GraphAdapter):
    """Real Graphiti runtime adapter via HTTP runtime endpoint."""

    mode = "real"
    backend = "graphiti"

    def __init__(self, base_url: str, api_key: str | None = None, group_id: str = "default"):
        if not base_url:
            raise ValueError("Graphiti base URL is required")
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        self._client = httpx.Client(base_url=base_url.rstrip("/"), timeout=10.0, headers=headers)
        self.group_id = group_id
        self.health_endpoint = os.getenv("ARN_GRAPHITI_HEALTH_ENDPOINT", "/health")
        self.ready_endpoint = os.getenv("ARN_GRAPHITI_READY_ENDPOINT", "/ready")
        self.edges_endpoint = os.getenv("ARN_GRAPHITI_EDGES_ENDPOINT", "/edges")
        self.search_related_endpoint = os.getenv("ARN_GRAPHITI_SEARCH_RELATED_ENDPOINT", "/search/related")
        self.strict_contract = os.getenv("ARN_GRAPHITI_STRICT_CONTRACT", "false").lower() == "true"
        # Connectivity check.
        health = self._client.get(self.health_endpoint)
        if health.status_code >= 400:
            ready = self._client.get(self.ready_endpoint)
            ready.raise_for_status()
        if self.strict_contract:
            self._validate_contract()

    def _validate_contract(self) -> None:
        response = self._client.post(
            self.search_related_endpoint,
            json={"entity": "__contract_probe__", "group_id": self.group_id},
        )
        response.raise_for_status()
        data = response.json()
        valid = isinstance(data, list) or (isinstance(data, dict) and isinstance(data.get("results"), list))
        if not valid:
            raise ValueError("Graphiti contract probe failed: expected list or {results: list}")

    def add_edge(self, src: str, rel: str, dst: str, provenance: str) -> None:
        payload = {
            "source": src,
            "relation": rel,
            "destination": dst,
            "provenance": provenance,
            "group_id": self.group_id,
        }
        response = self._client.post(self.edges_endpoint, json=payload)
        response.raise_for_status()

    def search_related(self, entity: str) -> list[dict]:
        response = self._client.post(self.search_related_endpoint, json={"entity": entity, "group_id": self.group_id})
        response.raise_for_status()
        data = response.json()
        if isinstance(data, dict) and isinstance(data.get("results"), list):
            return [item for item in data["results"] if isinstance(item, dict)]
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
        return []


@dataclass
class _Edge:
    src: str
    rel: str
    dst: str
    provenance: str


class FallbackGraphAdapter(GraphAdapter):
    """Temporary fallback adapter for offline/local development only."""

    mode = "fallback"
    backend = "in_memory"

    def __init__(self):
        self._edges: list[_Edge] = []

    def add_edge(self, src: str, rel: str, dst: str, provenance: str) -> None:
        self._edges.append(_Edge(src=src, rel=rel, dst=dst, provenance=provenance))

    def search_related(self, entity: str) -> list[dict]:
        return [
            {"src": e.src, "rel": e.rel, "dst": e.dst, "provenance": e.provenance}
            for e in self._edges
            if e.src == entity or e.dst == entity
        ]


class GraphitiClient:
    """Facade for graph plane supporting Graphiti runtime and Falkor paths."""

    def __init__(self, path: str):
        self.adapter: GraphAdapter
        self.mode = "fallback"
        self.backend = "in_memory"
        self.status = "fallback_in_memory"
        self.last_error: str | None = None

        backend = os.getenv("ARN_GRAPH_BACKEND", "auto").lower().strip()
        graphiti_url = os.getenv("ARN_GRAPHITI_URL", "").strip()
        graphiti_key = os.getenv("ARN_GRAPHITI_API_KEY", "").strip() or None
        graphiti_group_id = os.getenv("ARN_GRAPHITI_GROUP_ID", "default")

        candidates: list[tuple[str, callable]] = []
        if backend in {"auto", "graphiti"} and (graphiti_url or path.startswith("graphiti://") or path.startswith("http")):
            runtime_url = graphiti_url or path.replace("graphiti://", "https://", 1)
            candidates.append(("graphiti", lambda: GraphitiRuntimeAdapter(runtime_url, graphiti_key, graphiti_group_id)))
        if backend in {"auto", "falkor"} and (path.startswith("redis://") or path.startswith("rediss://")):
            candidates.append(("falkor", lambda: FalkorGraphAdapter(path)))

        for _, factory in candidates:
            try:
                self.adapter = factory()
                self.mode = self.adapter.mode
                self.backend = self.adapter.backend
                self.status = f"{self.mode}_{self.backend}"
                return
            except Exception as exc:
                self.last_error = str(exc)
                continue

        self.adapter = FallbackGraphAdapter()
        self.mode = self.adapter.mode
        self.backend = self.adapter.backend
        self.status = f"{self.mode}_{self.backend}"

    def add_edge(self, src: str, rel: str, dst: str, provenance: str) -> None:
        self.adapter.add_edge(src, rel, dst, provenance)

    def search_related(self, entity: str) -> list[dict]:
        return self.adapter.search_related(entity)
