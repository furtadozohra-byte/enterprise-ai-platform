import time

import litellm
from litellm import completion
from src.config import ANTHROPIC_API_KEY, configured_model
import os

if ANTHROPIC_API_KEY:  # a fresh install without a key must still import
    os.environ.setdefault("ANTHROPIC_API_KEY", ANTHROPIC_API_KEY)

# A busy or briefly unreachable model is tried again after these waits (seconds); if it still fails, the error is
# raised and the run flags that agent's work as missing, never clean. A rate limit is not retried here: a daily
# quota does not come back in seconds, so retrying would only spend it (the evaluator waits rate limits out itself).
# Found in the real-model run of 8 Dec 2026, where three agent calls and the answer check failed once and stopped.
RETRY_WAITS = (10, 30, 60)
_GAVE_UP = set()  # models that failed every try: later calls get one try each until one succeeds, so a model
# that is down costs a run seconds, not the job's whole time limit
TRANSIENT = (litellm.exceptions.ServiceUnavailableError, litellm.exceptions.InternalServerError,
             litellm.exceptions.BadGatewayError, litellm.exceptions.APIConnectionError, litellm.exceptions.Timeout)


class Reply(str):
    """The model's text, carrying the finish reason the provider gave (for example "stop", "length" or
    "content_filter"), so an empty or cut-off reply can be explained in the run's flags (run of 9 Dec 2026)."""
    def __new__(cls, text, finish_reason=None):
        obj = super().__new__(cls, text or "")
        obj.finish_reason = finish_reason
        return obj


def chat(messages: list, model: str | None = None) -> str:
    """
    Vendor-agnostic LLM gateway via LiteLLM.
    The model is one setting: LLM_MODEL, in LiteLLM's "provider/model" form, e.g.
    anthropic/claude-haiku-4-5 (default), openai/<model>, gemini/gemini-3.6-flash
    or azure/<your deployment>. Each provider reads its own key from the environment.
    """
    model = model or configured_model()
    if "/" not in model:  # a bare name keeps the original Anthropic default
        model = f"anthropic/{model}"
    waits = () if model in _GAVE_UP else RETRY_WAITS
    for wait in (*waits, None):
        try:
            response = completion(model=model, messages=messages)
            _GAVE_UP.discard(model)
            choice = response.choices[0]
            return Reply(choice.message.content, getattr(choice, "finish_reason", None))
        except litellm.exceptions.RateLimitError:
            raise
        except TRANSIENT:
            if wait is None:
                _GAVE_UP.add(model)
                raise
            time.sleep(wait)


if __name__ == "__main__":
    result = chat([{"role": "user", "content": "Say 'LLM Gateway operational' and nothing else."}])
    print(result)
