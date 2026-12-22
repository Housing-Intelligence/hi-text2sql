from databricks import sql
from databricks.sdk.core import Config, oauth_service_principal

from app.config.settings import (
    DATABRICKS_HOST,
    DATABRICKS_HTTP_PATH,
    DATABRICKS_CLIENT_ID,
    DATABRICKS_CLIENT_SECRET,
)


def get_connection():

    config = Config(
        host=f"https://{DATABRICKS_HOST}",
        client_id=DATABRICKS_CLIENT_ID,
        client_secret=DATABRICKS_CLIENT_SECRET,
        scopes=["sql:restricted-query"],
    )

    return sql.connect(
        server_hostname=DATABRICKS_HOST,
        http_path=DATABRICKS_HTTP_PATH,
        credentials_provider=lambda: oauth_service_principal(config),
    )

def inspect_table_description(
    cursor,
    catalog,
    schema,
    table,
):
    query = f"""
        SELECT
            comment
        FROM `{catalog}`.information_schema.tables
        WHERE table_schema = '{schema}'
          AND table_name = '{table}'
    """

    cursor.execute(query)

    row = cursor.fetchone()

    if row is None:
        raise ValueError(
            f"Table not found or not visible: "
            f"{catalog}.{schema}.{table}"
        )

    return row[0]

def inspect_table(cursor, catalog, schema, table):
    query = f"""
        SELECT
            column_name,
            data_type,
            is_nullable,
            comment
        FROM `{catalog}`.information_schema.columns
        WHERE table_schema = '{schema}'
          AND table_name = '{table}'
        ORDER BY ordinal_position
    """

    cursor.execute(query)

    columns = [
        {
            "name": row[0],
            "data_type": row[1],
            "nullable": row[2],
            "description": row[3],
        }
        for row in cursor.fetchall()
    ]

    if not columns:
        raise ValueError(
            f"Table not found or not visible: "
            f"{catalog}.{schema}.{table}"
        )

    return columns

def inspect_sample_rows(
    cursor,
    catalog,
    schema,
    table,
    limit=5,
):
    query = f"""
        SELECT *
        FROM `{catalog}`.`{schema}`.`{table}`
        LIMIT {int(limit)}
    """

    cursor.execute(query)

    column_names = [
        column[0]
        for column in cursor.description
    ]

    rows = cursor.fetchall()

    sample_rows = [
        dict(zip(column_names, row))
        for row in rows
    ]

    return sample_rows