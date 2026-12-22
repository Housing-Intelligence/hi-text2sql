
class Text2SQLService:

    def __init__(self, generator, executor):
        self.generator = generator
        self.executor = executor

    def ask(self, question: str) -> dict:
        """
        End-to-end flow:
        Question -> SQL Generator -> Validator -> Executor
        """

        if not question or not question.strip():
            return {
                "status": "invalid_question",
                "error": "Question cannot be empty.",
            }

        # 1. Generate SQL
        try:
            generation = self.generator.generate(question)

        except Exception:
            # Log the full exception in the application layer.
            import logging
            logging.exception("SQL generation failed")

            return {
                "status": "generation_error",
                "error": "Failed to generate SQL.",
            }

        # 2. Handle cases where no table is relevant
        if generation.get("status") != "generated":
            return {
                "status": generation.get(
                    "status",
                    "generation_error",
                ),
                "sql": None,
                "selected_tables": generation.get(
                    "selected_tables",
                    [],
                ),
                "explanation": generation.get(
                    "explanation",
                    "",
                ),
                "data": None,
            }

        generated_sql = generation.get("sql")

        if not generated_sql:
            return {
                "status": "generation_error",
                "error": "Generator returned empty SQL.",
            }

        # 3. Execute.
        # SQLExecutor performs validation again before execution.
        execution = self.executor.execute(generated_sql)

        if execution.get("status") != "success":
            return {
                "status": execution.get("status"),
                "sql": generated_sql,
                "selected_tables": generation.get(
                    "selected_tables",
                    [],
                ),
                "explanation": generation.get(
                    "explanation",
                    "",
                ),
                "errors": execution.get("errors", []),
                "data": None,
            }

        # 4. Return the final result to the external Agent
        return {
            "status": "success",
            "sql": generated_sql,
            "selected_tables": generation.get(
                "selected_tables",
                [],
            ),
            "explanation": generation.get(
                "explanation",
                "",
            ),
            "data": {
                "columns": execution["columns"],
                "rows": execution["rows"],
                "row_count": execution["row_count"],
                "truncated": execution["truncated"],
            },
            "execution_time_ms": execution.get(
                "execution_time_ms"
            ),
            "referenced_tables": execution.get(
                "referenced_tables",
                [],
            ),
        }
