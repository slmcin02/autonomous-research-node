from __future__ import annotations

from dataclasses import dataclass


@dataclass
class _Edge:
    src: str
    rel: str
    dst: str
    provenance: str


class GraphitiClient:
    """Graphiti-compatible graph client using FalkorDB/FalkorDBLite (RedisGraph protocol)."""

    def __init__(self, path: str):
        # `path` now accepts a Redis/Falkor URI (e.g. redis://localhost:6379/0).
        self.graph_name = "arn_graph"
        self._enabled = False
        self._redis = None
        self._edges: list[_Edge] = []

        if path.startswith("redis://") or path.startswith("rediss://"):
            try:
                from redis import Redis

                self._redis = Redis.from_url(path, decode_responses=True)
                self._redis.ping()
                self._enabled = True
                self._ensure_schema()
            except Exception:
                # Keep non-breaking behavior for local/offline tests.
                self._enabled = False

    def _query(self, cypher: str) -> list:
        if not self._enabled or self._redis is None:
            return []
        result = self._redis.execute_command("GRAPH.QUERY", self.graph_name, cypher, "--compact")
        if isinstance(result, list) and result:
            return result[0] if isinstance(result[0], list) else []
        return []

    def _ensure_schema(self) -> None:
        self._query("CREATE INDEX FOR (n:Entity) ON (n.id)")

    def add_edge(self, src: str, rel: str, dst: str, provenance: str) -> None:
        if self._enabled:
            safe_rel = "".join(c if c.isalnum() else "_" for c in rel.upper())
            cypher = (
                "MERGE (s:Entity {id: $src}) "
                "MERGE (d:Entity {id: $dst}) "
                f"MERGE (s)-[r:{safe_rel}]->(d) "
                "SET r.provenance = $provenance, r.updated_at = timestamp()"
            )
            params = (
                cypher.replace("$src", f"'{src}'")
                .replace("$dst", f"'{dst}'")
                .replace("$provenance", f"'{provenance}'")
            )
            self._query(params)
            return
        self._edges.append(_Edge(src=src, rel=rel, dst=dst, provenance=provenance))

    def search_related(self, entity: str) -> list[dict]:
        if self._enabled:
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

        return [
            {"src": e.src, "rel": e.rel, "dst": e.dst, "provenance": e.provenance}
            for e in self._edges
            if e.src == entity or e.dst == entity
        ]
