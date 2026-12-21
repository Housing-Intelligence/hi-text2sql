import json
from pathlib import Path

from app.schema.allowlist import ALLOWLIST
from app.schema.inspector import (
    get_connection,
    inspect_table,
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

                context["tables"].append({
                    "full_name": (
                        f'{item["catalog"]}.'
                        f'{item["schema"]}.'
                        f'{item["table"]}'
                    ),
                    "columns": columns,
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
        json.dumps(context, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(f"Schema context generated: {output_path}")
    print(f"Tables inspected: {len(context['tables'])}")


if __name__ == "__main__":
    main()