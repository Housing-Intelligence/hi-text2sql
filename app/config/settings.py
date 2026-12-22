import os
from dotenv import load_dotenv

load_dotenv()

DATABRICKS_HOST = os.environ["DATABRICKS_HOST"]
DATABRICKS_HTTP_PATH = os.environ["DATABRICKS_HTTP_PATH"]
DATABRICKS_CLIENT_ID = os.environ["DATABRICKS_CLIENT_ID"]
DATABRICKS_CLIENT_SECRET = os.environ["DATABRICKS_CLIENT_SECRET"]
DATABRICKS_LLM_MODEL = os.getenv(
    "DATABRICKS_LLM_MODEL",
    "databricks-qwen3-next-80b-a3b-instruct",
)

SQL_MAX_LIMIT = int(os.getenv("SQL_MAX_LIMIT", "1000"))
SQL_MAX_RESULT_ROWS = int(
    os.getenv("SQL_MAX_RESULT_ROWS", "1000")
)
SQL_QUERY_TIMEOUT_SECONDS = int(
    os.getenv("SQL_QUERY_TIMEOUT_SECONDS", "60")
)

API_KEY = os.environ["API_KEY"]
