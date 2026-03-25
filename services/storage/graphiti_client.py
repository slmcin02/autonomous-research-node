from __future__ import annotations

from dataclasses import dataclass

import httpx

from services.config import get_settings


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
    mode = "real"
    backend = "graphiti"

    def __init__(self, base_url: str, api_key: str | None = None, group_id: str = "default"):
        if not base_url:
            raise ValueError("Graphiti base URL is required")
        cfg = get_settings()
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        self._client = httpx.Client(base_url=base_url.rstrip("/"), timeout=10.0, headers=headers)
        self.group_id = group_id
        self.health_endpoint = cfg.graphiti_health_endpoint
        self.ready_endpoint = cfg.graphiti_ready_endpoint
        self.edges_endpoint = cfg.graphiti_edges_endpoint
        self.search_related_endpoint = cfg.graphiti_search_related_endpoint
        self.strict_contract = cfg.graphiti_strict_contract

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
        response = self._client.post(
            self.edges_endpoint,
            json={
                "source": src,
                "relation": rel,
                "destination": dst,
                "provenance": provenance,
                "group_id": self.group_id,
            },
        )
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
        cfg = get_settings()
        self.adapter: GraphAdapter
        self.mode = "fallback"
        self.backend = "in_memory"
        self.status = "fallback_in_memory"
        self.last_error: str | None = None

        strict_requested_real = cfg.graph_backend in {"falkor", "graphiti"}

        graphiti_key = cfg.graphiti_api_key or None
        candidates: list[tuple[str, callable]] = []
        if cfg.graph_backend in {"auto", "graphiti"} and (
            cfg.graphiti_url or path.startswith("graphiti://") or path.startswith(("http://", "https://"))
        ):
            runtime_url = cfg.graphiti_url or path.replace("graphiti://", "https://", 1)
            candidates.append(("graphiti", lambda: GraphitiRuntimeAdapter(runtime_url, graphiti_key, cfg.graphiti_group_id)))
        if cfg.graph_backend in {"auto", "falkor"} and path.startswith(("redis://", "rediss://")):
            candidates.append(("falkor", lambda: FalkorGraphAdapter(path)))

        if strict_requested_real and not candidates:
            raise ValueError(
                f"Graph backend '{cfg.graph_backend}' requested but configuration is incomplete. "
                "Check ARN_GRAPH_PATH/ARN_GRAPHITI_URL."
            )

        for backend_name, factory in candidates:
            try:
                self.adapter = factory()
                self.mode = self.adapter.mode
                self.backend = self.adapter.backend
                self.status = f"{self.mode}_{self.backend}"
                return
            except Exception as exc:
                self.last_error = f"{backend_name}: {exc}"
                continue

        if strict_requested_real:
            raise RuntimeError(f"Requested real graph backend '{cfg.graph_backend}' failed startup: {self.last_error}")

        self.adapter = FallbackGraphAdapter()
        self.mode = self.adapter.mode
        self.backend = self.adapter.backend
        self.status = f"{self.mode}_{self.backend}"

    def add_edge(self, src: str, rel: str, dst: str, provenance: str) -> None:
        self.adapter.add_edge(src, rel, dst, provenance)

    def search_related(self, entity: str) -> list[dict]:
        return self.adapter.search_related(entity)
