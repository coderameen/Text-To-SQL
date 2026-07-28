"""Pydantic request/response models for the API."""
from typing import Any

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000, description="Natural language question")


class QueryResponse(BaseModel):
    question: str
    sql: str | None = None
    columns: list[str] = []
    rows: list[dict[str, Any]] = []
    row_count: int = 0
    truncated: bool = False
    answer: str
    elapsed_ms: int
    error: str | None = None
