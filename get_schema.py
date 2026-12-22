import json
from pathlib import Path

from app.schema.allowlist import ALLOWLIST
from app.schema.inspector import (
    get_connection,
    inspect_table,
    inspect_table_description,
    inspect_sample_rows,
)


def build_schema_context():
    context = {
        "tables": []
    }

    with get_connection() as connection:
        with connection.cursor() as cursor:

            for item in ALLOWLIST:

                columns = inspect_table(
                    cursor=cursor,
                    catalog=item["catalog"],
                    schema=item["schema"],
                    table=item["table"],
                )

                table_description = inspect_table_description(
                    cursor=cursor,
                    catalog=item["catalog"],
                    schema=item["schema"],
                    table=item["table"],
                )

                sample_rows = inspect_sample_rows(
                    cursor=cursor,
                    catalog=item["catalog"],
                    schema=item["schema"],
                    table=item["table"],
                    limit=5,
                )

                context["tables"].append({
                    "full_name": (
                        f'{item["catalog"]}.'
                        f'{item["schema"]}.'
                        f'{item["table"]}'
                    ),
                    "description": table_description,
                    "columns": columns,
                    "sample_rows": sample_rows,
                })



    return context


def main():
    context = build_schema_context()

    output_path = Path("artifacts/schema_context.json")
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path.write_text(
        json.dumps(context, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )

    print(f"Schema context generated: {output_path}")
    print(f"Tables inspected: {len(context['tables'])}")


if __name__ == "__main__":
    main()