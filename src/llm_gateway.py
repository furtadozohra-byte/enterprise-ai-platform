from litellm import completion
from src.config import ANTHROPIC_API_KEY
import os

if ANTHROPIC_API_KEY:  # a fresh install without a key must still import
    os.environ.setdefault("ANTHROPIC_API_KEY", ANTHROPIC_API_KEY)

def chat(messages: list, model: str | None = None) -> str:
    """
    Vendor-agnostic LLM gateway via LiteLLM.
    The model is one setting: LLM_MODEL, in LiteLLM's "provider/model" form, e.g.
    anthropic/claude-haiku-4-5 (default), openai/gpt-4o-mini, gemini/gemini-2.5-flash
    or azure/<your deployment>. Each provider reads its own key from the environment.
    """
    model = model or os.getenv("LLM_MODEL", "anthropic/claude-haiku-4-5")
    if "/" not in model:  # a bare name keeps the original Anthropic default
        model = f"anthropic/{model}"
    response = completion(model=model, messages=messages)
    return response.choices[0].message.content


if __name__ == "__main__":
    result = chat([{"role": "user", "content": "Say 'LLM Gateway operational' and nothing else."}])
    print(result)
