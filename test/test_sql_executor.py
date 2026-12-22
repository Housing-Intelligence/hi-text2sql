
import json

from app.validator.sql_validator import SQLValidator
from app.executor.sql_executor import SQLExecutor


def main():

    validator = SQLValidator()

    executor = SQLExecutor(
        validator=validator,
        max_result_rows=1000,
    )

    sql_query = """
    SELECT
        community
    FROM dbt_databricks_hi.gold_text2sql.sales_transaction
    WHERE community IS NOT NULL
    LIMIT 5
    """

    result = executor.execute(sql_query)

    print(json.dumps(
        result,
        indent=2,
        ensure_ascii=False,
    ))

    if result["status"] != "success":
        raise RuntimeError(
            f"SQL execution failed: {result}"
        )


if __name__ == "__main__":
    main()
