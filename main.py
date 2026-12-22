
import json
import logging

from app.llm.client import LLMClient
from app.sql_generator.generator import SQLGenerator
from app.validator.sql_validator import SQLValidator
from app.executor.sql_executor import SQLExecutor
from app.service.text2sql_service import Text2SQLService

from app.config import settings


def create_service():

    # 1. LLM client
    llm = LLMClient(
        temperature=0.0,
        max_tokens=2000,
    )

    # 2. SQL Generator
    generator = SQLGenerator(llm)

    # 3. SQL Validator
    validator = SQLValidator()

    # 4. Databricks SQL Executor
    executor = SQLExecutor(
        validator=validator,
        max_result_rows=settings.SQL_MAX_RESULT_ROWS,
    )

    # 5. Unified service
    return Text2SQLService(
        generator=generator,
        executor=executor,
    )


def main():

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    service = create_service()

    question = input("Enter your question: ").strip()

    result = service.ask(question)

    print("\n========== Text-to-SQL Result ==========\n")

    print(json.dumps(
        result,
        indent=2,
        ensure_ascii=False,
        default=str,
    ))


if __name__ == "__main__":
    main()
