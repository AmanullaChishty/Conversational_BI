import os
from typing import Final

AWS_REGION: Final[str] = os.getenv("AWS_REGION", "us-east-1")
GLUE_DB_NAME: Final[str] = os.getenv("GLUE_DB_NAME", "arc-genbi-poc-db")
GLUE_BUCKET: Final[str] = os.getenv("GLUE_BUCKET", "arc-genbi-poc")
ANTHROPIC_API_KEY: Final[str] = os.getenv("ANTHROPIC_API_KEY", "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")

if not ANTHROPIC_API_KEY:
    raise EnvironmentError("Missing ANTHROPIC_API_KEY")  # Fail fast