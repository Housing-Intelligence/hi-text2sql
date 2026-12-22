
import json

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.serving import (
    ChatMessage,
    ChatMessageRole,
)
from databricks.sdk.core import Config

from app.config.settings import (
    DATABRICKS_HOST,
    DATABRICKS_CLIENT_ID,
    DATABRICKS_CLIENT_SECRET,
    DATABRICKS_LLM_MODEL,
)

class LLMClient:

    def __init__(
        self,
        model=DATABRICKS_LLM_MODEL,
        temperature=0.0,
        max_tokens=2000,
    ):
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

        host = DATABRICKS_HOST

        if not host.startswith("https://"):
            host = f"https://{host}"

        config = Config(
            host=host,
            client_id=DATABRICKS_CLIENT_ID,
            client_secret=DATABRICKS_CLIENT_SECRET,
            scopes=[
                "model-serving",
            ],
        )

        self.client = WorkspaceClient(config=config)

    def generate_text(
        self,
        system_prompt,
        user_prompt,
    ):
        """
        Generate text using Databricks Model Serving.
        """

        response = self.client.serving_endpoints.query(
            name=self.model,
            messages=[
                ChatMessage(
                    role=ChatMessageRole.SYSTEM,
                    content=system_prompt,
                ),
                ChatMessage(
                    role=ChatMessageRole.USER,
                    content=user_prompt,
                ),
            ],
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )

        if not response.choices:
            raise RuntimeError(
                "Databricks returned no completion choices."
            )

        content = response.choices[0].message.content

        if not content:
            raise RuntimeError(
                "Databricks returned empty model content."
            )

        return content.strip()

    def generate_json(
        self,
        system_prompt,
        user_prompt,
    ):
        """
        Generate JSON and parse the model response.
        """

        content = self.generate_text(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )

        # Remove markdown code fences if present.
        if content.startswith("```"):
            lines = content.splitlines()

            if lines[-1].strip() == "```":
                lines = lines[:-1]

            lines = lines[1:]
            content = "\n".join(lines).strip()

            if content.startswith("json"):
                content = content[4:].strip()

        try:
            result = json.loads(content)

        except json.JSONDecodeError as exc:
            raise ValueError(
                f"LLM returned invalid JSON: {content}"
            ) from exc

        if not isinstance(result, dict):
            raise ValueError(
                "LLM JSON response must be an object."
            )

        return result
