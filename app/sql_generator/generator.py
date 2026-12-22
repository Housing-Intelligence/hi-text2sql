
from app.schema.retriever import (
    load_schema_context,
    get_table_catalog,
    retrieve_selected_tables,
)

from app.sql_generator.prompts import (
    TABLE_SELECTION_SYSTEM_PROMPT,
    SQL_GENERATION_SYSTEM_PROMPT,
    build_table_selection_prompt,
    build_sql_generation_prompt,
)

from app.llm.client import LLMClient

class SQLGenerator:

    def __init__(self, llm):
        self.llm = llm

    def generate(self, question):

        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")

        # Load schema metadata
        context = load_schema_context()

        # Build compact table catalog
        catalog = get_table_catalog(context)

        # Ask LLM to select relevant tables
        selection_result = self.llm.generate_json(
            system_prompt=TABLE_SELECTION_SYSTEM_PROMPT,
            user_prompt=build_table_selection_prompt(
                question,
                catalog,
            ),
        )

        selected_tables = selection_result.get(
            "selected_tables",
            [],
        )

        if not selected_tables:
            return {
                "status": "no_relevant_tables",
                "sql": None,
                "selected_tables": [],
                "explanation": selection_result.get(
                    "reason",
                    "No available table can answer this question.",
                ),
            }

        # Retrieve full schema for selected tables
        selected_context = retrieve_selected_tables(
            context,
            selected_tables,
        )

        # Generate SQL
        generation_result = self.llm.generate_json(
            system_prompt=SQL_GENERATION_SYSTEM_PROMPT,
            user_prompt=build_sql_generation_prompt(
                question,
                selected_context,
            ),
        )

        return {
            "status": "generated",
            "sql": generation_result["sql"],
            "selected_tables": selected_tables,
            "explanation": generation_result.get(
                "explanation",
                "",
            ),
        }

def main():

    llm = LLMClient(
        temperature=0.0,
        max_tokens=2000,
    )

    generator = SQLGenerator(llm)

    result = generator.generate(
        "What is the average transaction price "
        "for each community in Beijing?"
    )

    print(result)


if __name__ == "__main__":
    main()