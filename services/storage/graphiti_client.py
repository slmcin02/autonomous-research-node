from __future__ import annotations

from dataclasses import dataclass


class GraphAdapter:
    mode: str = "unknown"

    def add_edge(self, src: str, rel: str, dst: str, provenance: str) -> None:
        raise NotImplementedError

    def search_related(self, entity: str) -> list[dict]:
        raise NotImplementedError


class GraphitiFalkorAdapter(GraphAdapter):
    """Real graph backend adapter using FalkorDB/FalkorDBLite (RedisGraph protocol)."""

    mode = "real"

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
            "MERGE (s:Entity {id: $src}) "
            "MERGE (d:Entity {id: $dst}) "
            f"MERGE (s)-[r:{safe_rel}]->(d) "
            "SET r.provenance = $provenance, r.updated_at = timestamp()"
        )
        cypher = cypher.replace("$src", f"'{src}'").replace("$dst", f"'{dst}'").replace("$provenance", f"'{provenance}'")
        self._query(cypher)

    def search_related(self, entity: str) -> list[dict]:
        cypher = (
            "MATCH (s:Entity)-[r]->(d:Entity) "
            f"WHERE s.id = '{entity}' OR d.id = '{entity}' "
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


@dataclass
class _Edge:
    src: str
    rel: str
    dst: str
    provenance: str


class FallbackGraphAdapter(GraphAdapter):
    """Temporary fallback adapter for offline/local development only."""

    mode = "fallback"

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
    """Facade preserving API while exposing explicit real vs fallback graph adapter modes."""

    def __init__(self, path: str):
        self.adapter: GraphAdapter
        self.mode = "fallback"
        if path.startswith("redis://") or path.startswith("rediss://"):
            try:
                self.adapter = GraphitiFalkorAdapter(path)
                self.mode = self.adapter.mode
                return
            except Exception:
                pass

        self.adapter = FallbackGraphAdapter()
        self.mode = self.adapter.mode

    def add_edge(self, src: str, rel: str, dst: str, provenance: str) -> None:
        self.adapter.add_edge(src, rel, dst, provenance)

    def search_related(self, entity: str) -> list[dict]:
        return self.adapter.search_related(entity)
