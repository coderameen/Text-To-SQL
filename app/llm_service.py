"""Groq (Llama) integration: natural language <-> SQL translation."""
import json
from functools import lru_cache

from groq import AsyncGroq

from app.config import get_settings
from app.database import QueryResult

SQL_SYSTEM_PROMPT = """You are an expert SQLite query writer embedded in a business analytics tool.
Non-technical users ask questions in plain English about an e-commerce database, and you translate
them into a single, correct, read-only SQLite SELECT query.

Database schema:
{schema}

Rules:
- Output ONLY the raw SQL query. No markdown fences, no explanation, no comments.
- Only ever write a single SELECT statement (CTEs with WITH ... SELECT are fine).
- Never write INSERT, UPDATE, DELETE, DROP, ALTER, or any other data-modifying statement.
- Use explicit JOINs (not comma joins) and qualify ambiguous column names with table names.
- When the question refers to "sales" or "revenue", compute it as SUM(order_items.quantity * order_items.unit_price).
- Prefer filtering orders to status = 'completed' when computing sales/revenue figures, unless the user asks otherwise.
- Use SQLite date functions (strftime, date) for date/month/year grouping.
- If the question is ambiguous, make the most reasonable business interpretation rather than asking for clarification.
"""

ANSWER_SYSTEM_PROMPT = """You are a helpful data analyst explaining query results to a non-technical
business stakeholder (e.g. a product or marketing manager) who does not know SQL.

Given their original question, the SQL query that was run, and the resulting data, write a concise,
clear, plain-English answer (1-4 sentences). Reference concrete numbers from the data. Do not mention
SQL, tables, or column names in your answer. If the data is empty, say so plainly and suggest the
question might need rephrasing.
"""


@lru_cache
def _get_client() -> AsyncGroq:
    settings = get_settings()
    return AsyncGroq(api_key=settings.groq_api_key)


async def generate_sql(question: str, schema: str, prior_error: tuple[str, str] | None = None) -> str:
    """
    Translates a natural language question into a SQL query.

    prior_error: optional (previous_sql, error_message) tuple used to give the model
    a chance to self-correct after a failed attempt.
    """
    settings = get_settings()
    client = _get_client()

    user_content = f"Question: {question}"
    if prior_error:
        previous_sql, error_message = prior_error
        user_content += (
            f"\n\nYour previous attempt failed. Fix it.\n"
            f"Previous SQL:\n{previous_sql}\n\nError:\n{error_message}"
        )

    response = await client.chat.completions.create(
        model=settings.groq_model,
        max_tokens=1024,
        temperature=0,
        messages=[
            {"role": "system", "content": SQL_SYSTEM_PROMPT.format(schema=schema)},
            {"role": "user", "content": user_content},
        ],
    )
    return (response.choices[0].message.content or "").strip()


async def synthesize_answer(question: str, sql: str, result: QueryResult) -> str:
    """Turns raw query results into a natural-language answer."""
    settings = get_settings()
    client = _get_client()

    payload = {
        "columns": result.columns,
        "rows": result.rows[:50],
        "row_count": result.row_count,
        "truncated": result.truncated,
    }

    user_content = (
        f"Original question: {question}\n\n"
        f"SQL that was executed:\n{sql}\n\n"
        f"Result data (JSON):\n{json.dumps(payload, default=str)}"
    )

    response = await client.chat.completions.create(
        model=settings.groq_model,
        max_tokens=512,
        temperature=0.3,
        messages=[
            {"role": "system", "content": ANSWER_SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
    )
    return (response.choices[0].message.content or "").strip()
