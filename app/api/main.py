
import logging
import secrets

from contextlib import asynccontextmanager

from fastapi import (
    FastAPI,
    Header,
    HTTPException,
    Request,
    Depends,
)
from fastapi.concurrency import run_in_threadpool

from app.config import settings
from app.service.factory import create_service
from app.api.schemas import (
    QueryRequest,
    QueryResponse,
    ValidateResponse,
)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):

    logger.info("Initializing Text-to-SQL service")

    app.state.text2sql_service = create_service()

    logger.info("Text-to-SQL service initialized")

    yield

    logger.info("Text-to-SQL service shutting down")


app = FastAPI(
    title="Housing Intelligence Text-to-SQL API",
    description="Text-to-SQL API powered by Databricks.",
    version="1.0.0",
    lifespan=lifespan,
)


def verify_api_key(
    x_api_key: str = Header(..., alias="X-API-Key"),
):
    if not secrets.compare_digest(
        x_api_key,
        settings.API_KEY,
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid API key.",
        )


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "hi-text2sql",
        "version": "1.0.0",
    }


@app.post(
    "/v1/query",
    response_model=QueryResponse,
)
async def query(
    payload: QueryRequest,
    request: Request,
    _: None = Depends(verify_api_key),
):

    service = request.app.state.text2sql_service

    try:
        result = await run_in_threadpool(
            service.ask,
            payload.question,
        )

        return result

    except Exception:
        logger.exception("Text-to-SQL query failed")

        raise HTTPException(
            status_code=500,
            detail="Internal Text-to-SQL service error.",
        )


@app.post(
    "/v1/validate",
    response_model=ValidateResponse,
)
async def validate(
    payload: QueryRequest,
    request: Request,
    _: None = Depends(verify_api_key),
):

    service = request.app.state.text2sql_service

    try:
        generation = await run_in_threadpool(
            service.generator.generate,
            payload.question,
        )

        if generation.get("status") != "generated":
            return {
                "status": generation.get("status"),
                "selected_tables": generation.get(
                    "selected_tables", []
                ),
                "explanation": generation.get(
                    "explanation", ""
                ),
            }

        validation = service.executor.validator.validate(
            generation["sql"]
        )

        return {
            "status": (
                "valid" if validation.valid else "rejected"
            ),
            "sql": (
                validation.normalized_sql
                if validation.valid
                else generation["sql"]
            ),
            "selected_tables": generation.get(
                "selected_tables", []
            ),
            "explanation": generation.get(
                "explanation", ""
            ),
            "errors": validation.errors,
            "referenced_tables": validation.referenced_tables,
        }

    except Exception:
        logger.exception("SQL validation request failed")

        raise HTTPException(
            status_code=500,
            detail="Internal SQL validation error.",
        )
