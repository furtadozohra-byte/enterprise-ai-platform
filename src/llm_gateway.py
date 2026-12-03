from litellm import completion
from src.config import ANTHROPIC_API_KEY
import os

if ANTHROPIC_API_KEY:  # a fresh install without a key must still import
    os.environ.setdefault("ANTHROPIC_API_KEY", ANTHROPIC_API_KEY)

def chat(messages: list, model: str = "claude-haiku-4-5") -> str:
    """
    Vendor agnostic LLM gateway via LiteLLM.
    Default: claude-haiku-4-5 (fastest, cheapest).
    Swap model string to use any provider.
    """
    response = completion(
        model=f"anthropic/{model}",
        messages=messages
    )
    return response.choices[0].message.content

if __name__ == "__main__":
    result = chat([{"role": "user", "content": "Say 'LLM Gateway operational' and nothing else."}])
    print(result)
