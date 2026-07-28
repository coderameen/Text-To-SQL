"""FastAPI application: serves the chat UI and the NL -> SQL -> answer API."""
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from app import database, llm_service
from app.config import BASE_DIR
from app.database import QueryExecutionError, QueryResult
from app.schemas import QueryRequest, QueryResponse
from app.sql_guard import UnsafeQueryError, sanitize_and_validate
from data.seed_db import ensure_database

MAX_SQL_ATTEMPTS = 2
STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    ensure_database()
    yield


app = FastAPI(
    title="Text-to-SQL Assistant",
    description="Ask questions about e-commerce data in plain English.",
    lifespan=lifespan,
)


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/favicon.ico", include_in_schema=False)
async def favicon() -> Response:
    return Response(status_code=204)


async def _generate_and_run_sql(question: str, schema: str) -> tuple[str | None, QueryResult | None, str | None]:
    """
    Attempts to translate the question to SQL and execute it, giving the model
    one self-correction chance if the first attempt is unsafe or fails to run.
    """
    prior_error: tuple[str, str] | None = None
    last_sql: str | None = None
    last_error: str | None = None

    for _ in range(MAX_SQL_ATTEMPTS):
        raw_sql = await llm_service.generate_sql(question, schema, prior_error)
        last_sql = raw_sql
        try:
            clean_sql = sanitize_and_validate(raw_sql)
            last_sql = clean_sql
            result = database.run_select_query(clean_sql)
            return clean_sql, result, None
        except (UnsafeQueryError, QueryExecutionError) as exc:
            last_error = str(exc)
            prior_error = (raw_sql, last_error)

    return last_sql, None, last_error


@app.post("/api/query", response_model=QueryResponse)
async def query(request: QueryRequest) -> QueryResponse:
    start = time.perf_counter()
    schema = database.get_schema_description()

    try:
        sql, result, error = await _generate_and_run_sql(request.question, schema)
    except Exception as exc:  # LLM/network failure, etc.
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return QueryResponse(
            question=request.question,
            answer="I couldn't reach the AI model to process that question. Please try again.",
            elapsed_ms=elapsed_ms,
            error=str(exc),
        )

    if result is None:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return QueryResponse(
            question=request.question,
            sql=sql,
            answer=(
                "I couldn't turn that question into a valid, safe query against the "
                "database. Try rephrasing it or being more specific."
            ),
            elapsed_ms=elapsed_ms,
            error=error,
        )

    try:
        answer = await llm_service.synthesize_answer(request.question, sql, result)
    except Exception as exc:
        answer = "The query ran successfully, but I couldn't write a summary. See the data below."
        error = str(exc)

    elapsed_ms = int((time.perf_counter() - start) * 1000)
    return QueryResponse(
        question=request.question,
        sql=sql,
        columns=result.columns,
        rows=result.rows,
        row_count=result.row_count,
        truncated=result.truncated,
        answer=answer,
        elapsed_ms=elapsed_ms,
        error=error,
    )


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
