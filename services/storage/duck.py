from pathlib import Path
import sqlite3


class DuckDBClient:
    """DuckDB-compatible analytics interface backed by sqlite when duckdb isn't available."""

    def __init__(self, path: str):
        db_path = Path(path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db_path)
        self.conn.execute(
            """
            create table if not exists run_metrics (
                run_id text,
                metric text,
                value real,
                created_at text default (datetime('now'))
            )
            """
        )
        self.conn.commit()

    def write_metric(self, run_id: str, metric: str, value: float) -> None:
        self.conn.execute("insert into run_metrics(run_id, metric, value) values (?, ?, ?)", [run_id, metric, value])
        self.conn.commit()
