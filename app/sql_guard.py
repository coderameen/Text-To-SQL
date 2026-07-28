"""
Safety layer that ensures the LLM can only ever run read-only, single-statement
SELECT queries against the database. This is the last line of defense before
anything the model generates touches the real database connection.
"""
import re

import sqlparse
from sqlparse.sql import Statement
from sqlparse.tokens import DDL, DML

FORBIDDEN_KEYWORDS = {
    "insert", "update", "delete", "drop", "alter", "create", "replace",
    "truncate", "attach", "detach", "pragma", "vacuum", "reindex", "grant",
    "revoke", "begin", "commit", "rollback",
}


class UnsafeQueryError(ValueError):
    """Raised when a generated query fails the safety checks."""


def _strip_sql_fence(raw_sql: str) -> str:
    """Removes markdown code fences the model sometimes wraps SQL in."""
    text = raw_sql.strip()
    text = re.sub(r"^```(?:sql)?", "", text, flags=re.IGNORECASE).strip()
    text = re.sub(r"```$", "", text).strip()
    return text


def sanitize_and_validate(raw_sql: str) -> str:
    """
    Cleans up model output and enforces that it is exactly one read-only
    SELECT (or WITH ... SELECT) statement.

    Returns the cleaned SQL string, or raises UnsafeQueryError.
    """
    sql = _strip_sql_fence(raw_sql)
    if not sql:
        raise UnsafeQueryError("The model returned an empty query.")

    parsed = [s for s in sqlparse.parse(sql) if s.token_first(skip_cm=True) is not None]
    if len(parsed) == 0:
        raise UnsafeQueryError("The model returned an empty query.")
    if len(parsed) > 1:
        raise UnsafeQueryError("Only a single SQL statement is allowed.")

    statement: Statement = parsed[0]
    first_token = statement.token_first(skip_cm=True)
    stmt_type = first_token.value.lower() if first_token else ""

    if stmt_type not in ("select", "with"):
        raise UnsafeQueryError(
            f"Only SELECT queries are allowed for this assistant (got '{stmt_type.upper()}')."
        )

    for token in statement.flatten():
        value_lower = token.value.lower()
        if (token.ttype is DDL) or (token.ttype is DML and value_lower != "select"):
            raise UnsafeQueryError(f"Disallowed SQL keyword detected: '{token.value}'.")
        if value_lower in FORBIDDEN_KEYWORDS:
            raise UnsafeQueryError(f"Disallowed SQL keyword detected: '{token.value}'.")

    # Guard against stacked statements via a trailing semicolon + extra SQL.
    cleaned = sql.strip().rstrip(";").strip()
    if ";" in cleaned:
        raise UnsafeQueryError("Multiple statements are not allowed.")

    return cleaned
