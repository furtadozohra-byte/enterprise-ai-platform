from dotenv import load_dotenv
import os

# Tests set PLATFORM_NO_DOTENV=1 so a real key in .env can never be picked up and spent.
if os.getenv("PLATFORM_NO_DOTENV") != "1":
    load_dotenv()

AZURE_API_KEY = os.getenv("AZURE_API_KEY")
AZURE_API_BASE = os.getenv("AZURE_API_BASE")
AZURE_API_VERSION = os.getenv("AZURE_API_VERSION")
AZURE_DEPLOYMENT_NAME = os.getenv("AZURE_DEPLOYMENT_NAME", "gpt-4o-mini")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY")
LANGFUSE_HOST = os.getenv("LANGFUSE_HOST")

CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./data/vectors")
APP_ENV = os.getenv("APP_ENV", "development")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")


def configured_model() -> str:
    """The model every agent call uses: LLM_MODEL in LiteLLM's "provider/model" form. A bare name keeps the
    original Anthropic default. Read at call time, so the gateway and each finding's stamp always agree."""
    model = os.getenv("LLM_MODEL", "anthropic/claude-haiku-4-5")
    return model if "/" in model else f"anthropic/{model}"
