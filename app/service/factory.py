
from app.llm.client import LLMClient
from app.sql_generator.generator import SQLGenerator
from app.validator.sql_validator import SQLValidator
from app.executor.sql_executor import SQLExecutor
from app.service.text2sql_service import Text2SQLService
from app.config import settings


def create_service():

    # LLM
    llm = LLMClient(
        temperature=0.0,
        max_tokens=3000,
    )

    # SQL Generator
    generator = SQLGenerator(llm)

    # SQL Validator
    validator = SQLValidator(
        max_limit=settings.SQL_MAX_LIMIT,
    )

    # Databricks SQL Executor
    executor = SQLExecutor(
        validator=validator,
        max_result_rows=settings.SQL_MAX_RESULT_ROWS,
    )

    return Text2SQLService(
        generator=generator,
        executor=executor,
    )
