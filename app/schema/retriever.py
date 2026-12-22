
import json
from pathlib import Path

from app.schema.allowlist import ALLOWLIST


SCHEMA_CONTEXT_PATH = Path("artifacts/schema_context.json")


def load_schema_context():
    with SCHEMA_CONTEXT_PATH.open(
        "r",
        encoding="utf-8",
    ) as f:
        return json.load(f)


def get_table_catalog(context):
    """
    Compact metadata for table selection.
    """

    return [
        {
            "full_name": table["full_name"],
            "description": table.get("description"),
        }
        for table in context["tables"]
    ]


def retrieve_selected_tables(context, selected_tables):
    """
    Return column definitions and sample data
    for selected allowlisted tables.
    """

    allowed_tables = {
        (
            f'{item["catalog"]}.'
            f'{item["schema"]}.'
            f'{item["table"]}'
        )
        for item in ALLOWLIST
    }

    selected = set(selected_tables)

    if not selected:
        raise ValueError("No tables selected.")

    invalid_tables = selected - allowed_tables

    if invalid_tables:
        raise ValueError(
            f"Selected tables are not in allowlist: "
            f"{sorted(invalid_tables)}"
        )

    table_map = {
        table["full_name"]: table
        for table in context["tables"]
    }

    missing_tables = selected - set(table_map)

    if missing_tables:
        raise ValueError(
            f"Schema metadata missing for: "
            f"{sorted(missing_tables)}"
        )

    return {
        "tables": [
            {
                "full_name": table_map[name]["full_name"],
                "description": table_map[name].get("description"),
                "columns": table_map[name]["columns"],
                "sample_rows": table_map[name].get(
                    "sample_rows",
                    [],
                ),
            }
            for name in sorted(selected)
        ]
    }
