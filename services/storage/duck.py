from __future__ import annotations

from pathlib import Path

import duckdb


class DuckDBClient:
    """Analytics plane backed by a real DuckDB database."""

    def __init__(self, path: str):
        db_path = Path(path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = duckdb.connect(str(db_path))
        self.conn.execute(
            """
            create table if not exists run_metrics (
                run_id varchar,
                metric varchar,
                value double,
                created_at timestamp default now()
            )
            """
        )

    def write_metric(self, run_id: str, metric: str, value: float) -> None:
        self.conn.execute(
            "insert into run_metrics(run_id, metric, value) values (?, ?, ?)",
            [run_id, metric, value],
        )

    def fetch_metrics(self, run_id: str) -> list[dict]:
        rows = self.conn.execute(
            "select run_id, metric, value, created_at from run_metrics where run_id = ? order by created_at",
            [run_id],
        ).fetchall()
        return [
            {"run_id": row[0], "metric": row[1], "value": row[2], "created_at": str(row[3])}
            for row in rows
        ]
