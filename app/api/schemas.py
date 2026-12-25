
from pydantic import BaseModel, Field
from typing import Any


class QueryRequest(BaseModel):
    question: str = Field(
        min_length=1,
        max_length=5000,
        description="Natural language question",
    )


class QueryResponse(BaseModel):
    status: str
    sql: str | None = None
    selected_tables: list[str] = []
    explanation: str | None = None
    data: dict[str, Any] | None = None
    errors: list[str] = []
    error: str | None = None
    execution_time_ms: float | None = None
    referenced_tables: list[str] = []


class ValidateResponse(BaseModel):
    status: str
    sql: str | None = None
    selected_tables: list[str] = []
    explanation: str | None = None
    errors: list[str] = []
    referenced_tables: list[str] = []
