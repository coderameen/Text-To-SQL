"""SQLite access layer: read-only connections, schema introspection, and query execution."""
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.config import get_settings


class QueryExecutionError(RuntimeError):
    """Raised when a validated query still fails to execute against SQLite."""


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int
    truncated: bool


def _connect_readonly(db_path: Path) -> sqlite3.Connection:
    # SQLite's own URI read-only mode is an extra safety net on top of the
    # SQL-level SELECT-only validation in app/sql_guard.py.
    uri = f"file:{db_path.as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def get_schema_description() -> str:
    """Builds a human/LLM-readable description of the database schema."""
    settings = get_settings()
    conn = _connect_readonly(settings.database_full_path)
    try:
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")
        tables = [row["name"] for row in cur.fetchall()]

        lines = []
        for table in tables:
            cur.execute(f"PRAGMA table_info({table})")
            columns = cur.fetchall()
            col_descriptions = [f"{col['name']} {col['type']}" for col in columns]

            cur.execute(f"PRAGMA foreign_key_list({table})")
            fks = cur.fetchall()
            fk_descriptions = [
                f"{table}.{fk['from']} -> {fk['table']}.{fk['to']}" for fk in fks
            ]

            lines.append(f"TABLE {table} ({', '.join(col_descriptions)})")
            for fk_desc in fk_descriptions:
                lines.append(f"  FOREIGN KEY: {fk_desc}")

        return "\n".join(lines)
    finally:
        conn.close()


def run_select_query(sql: str) -> QueryResult:
    """Executes a pre-validated, read-only SELECT query and returns bounded results."""
    settings = get_settings()
    conn = _connect_readonly(settings.database_full_path)
    try:
        cur = conn.cursor()
        cur.execute(sql)
        columns = [desc[0] for desc in cur.description] if cur.description else []

        limit = settings.max_result_rows
        raw_rows = cur.fetchmany(limit + 1)
        truncated = len(raw_rows) > limit
        raw_rows = raw_rows[:limit]

        rows = [dict(row) for row in raw_rows]
        return QueryResult(columns=columns, rows=rows, row_count=len(rows), truncated=truncated)
    except sqlite3.Error as exc:
        raise QueryExecutionError(str(exc)) from exc
    finally:
        conn.close()
