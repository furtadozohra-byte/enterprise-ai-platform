from langfuse import Langfuse
from src.config import LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_HOST
import functools
import time

langfuse = Langfuse(
    public_key=LANGFUSE_PUBLIC_KEY,
    secret_key=LANGFUSE_SECRET_KEY,
    host=LANGFUSE_HOST
)

def trace_agent(agent_name: str):
    """Decorator to trace any agent function in Langfuse."""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(state):
            start = time.time()
            try:
                result = func(state)
                duration = time.time() - start
                langfuse.create_event(
                    name=agent_name,
                    metadata={
                        "agent": agent_name,
                        "step_in": state.get("current_step"),
                        "step_out": result.get("current_step"),
                        "duration_ms": round(duration * 1000),
                        "status": "success"
                    }
                )
                return result
            except Exception as e:
                langfuse.create_event(
                    name=agent_name,
                    metadata={"agent": agent_name, "error": str(e), "status": "failed"}
                )
                raise
        return wrapper
    return decorator

def trace_llm_call(prompt: str, response: str, model: str = "claude-haiku-4-5"):
    """Trace individual LLM calls."""
    langfuse.create_event(
        name="llm_call",
        metadata={"model": model, "prompt_preview": prompt[:100], "response_preview": response[:100]}
    )

if __name__ == "__main__":
    langfuse.create_event(
        name="test_connection",
        metadata={"status": "Langfuse connected successfully"}
    )
    langfuse.flush()
    print("Langfuse observability operational")
    print(f"Check your dashboard at: {LANGFUSE_HOST}")
