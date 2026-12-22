import os
import time
import logging

from decimal import Decimal
from datetime import date, datetime, time as datetime_time
from dataclasses import asdict, is_dataclass

from dotenv import load_dotenv
from databricks import sql
from databricks.sdk.core import Config, oauth_service_principal

from app.validator.sql_validator import SQLValidator
from app.config import settings


load_dotenv()

logger = logging.getLogger(__name__)


class SQLExecutor:

    def __init__(
        self,
        validator,
        max_result_rows=None,
    ):
        self.validator = validator
        self.max_result_rows = (
            max_result_rows
            or settings.SQL_MAX_RESULT_ROWS
        )

        self.server_hostname = (
            settings.DATABRICKS_HOST
            .removeprefix("https://")
            .removeprefix("http://")
            .rstrip("/")
        )

        self.http_path = settings.DATABRICKS_HTTP_PATH

    def _credential_provider(self):

        config = Config(
            host=f"https://{self.server_hostname}",
            client_id=settings.DATABRICKS_CLIENT_ID,
            client_secret=settings.DATABRICKS_CLIENT_SECRET,
            scopes=["sql:restricted-query"],
        )

        return oauth_service_principal(config)

    def _connect(self):
        return sql.connect(
            server_hostname=self.server_hostname,
            http_path=self.http_path,
            credentials_provider=self._credential_provider,
        )

    @staticmethod
    def _serialize_value(value):

        if value is None:
            return None

        if isinstance(value, Decimal):
            # Preserve decimal precision.
            return str(value)

        if isinstance(value, (datetime, date, datetime_time)):
            return value.isoformat()

        if isinstance(value, bytes):
            return value.hex()

        if isinstance(value, (str, int, float, bool)):
            return value

        if isinstance(value, dict):
            return {
                str(k): SQLExecutor._serialize_value(v)
                for k, v in value.items()
            }

        if isinstance(value, (list, tuple)):
            return [
                SQLExecutor._serialize_value(v)
                for v in value
            ]

        if is_dataclass(value):
            return SQLExecutor._serialize_value(asdict(value))

        return str(value)

    def execute(self, sql_text: str) -> dict:

        # Always validate again before execution.
        validation = self.validator.validate(sql_text)

        if not validation.valid:
            return {
                "status": "rejected",
                "errors": validation.errors,
                "data": None,
            }

        validated_sql = validation.normalized_sql

        if not validated_sql:
            return {
                "status": "rejected",
                "errors": ["Validator did not return normalized SQL."],
                "data": None,
            }

        start_time = time.perf_counter()

        try:
            with self._connect() as connection:
                with connection.cursor() as cursor:

                    cursor.execute("SET STATEMENT_TIMEOUT = 30")
                    cursor.execute(validated_sql)

                    columns = (
                        [column[0] for column in cursor.description]
                        if cursor.description
                        else []
                    )

                    # Fetch one extra row to detect truncation.
                    fetched_rows = cursor.fetchmany(
                        self.max_result_rows + 1
                    )

                    truncated = (
                        len(fetched_rows) > self.max_result_rows
                    )

                    fetched_rows = fetched_rows[
                        :self.max_result_rows
                    ]

                    rows = [
                        {
                            column: self._serialize_value(value)
                            for column, value in zip(columns, row)
                        }
                        for row in fetched_rows
                    ]

            elapsed_ms = round(
                (time.perf_counter() - start_time) * 1000,
                2,
            )

            return {
                "status": "success",
                "columns": columns,
                "rows": rows,
                "row_count": len(rows),
                "truncated": truncated,
                "execution_time_ms": elapsed_ms,
                "referenced_tables": validation.referenced_tables,
            }

        except Exception:
            logger.exception("Databricks SQL execution failed")

            return {
                "status": "execution_error",
                "errors": [
                    "SQL execution failed. Check application logs."
                ],
                "data": None,
            }
