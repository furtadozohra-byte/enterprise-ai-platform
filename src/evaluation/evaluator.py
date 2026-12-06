"""Evaluation suite: real DeepEval metrics, judged by Google's Gemini (free tier by default).

Each question is answered by the platform's own RAG pipeline and model gateway, then scored by
two DeepEval metrics:
- Answer relevancy: does the answer address the question?
- Faithfulness: is every claim in the answer supported by the retrieved documents?
plus a deterministic keyword-coverage check. A judge error is reported as an error, never
replaced by an invented score.

Run: python3 src/evaluation/evaluator.py   (needs GEMINI_API_KEY; JUDGE_MODEL picks the judge)
"""
import os

# DeepEval telemetry off: it sends usage data, and its error-reporting setup crashed
# on a fresh install (sentry-sdk 3 removed an option it passes).
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

from deepeval.test_case import LLMTestCase  # noqa: E402

THRESHOLD = 0.7

CASES = [
    {
        "query": "What are the key considerations for AI governance in M&A?",
        "expected_keywords": ["governance", "risk", "compliance", "data"],
    },
    {
        "query": "What due diligence is required for AI assets?",
        "expected_keywords": ["due diligence", "model", "training", "performance"],
    },
]


# Gemini's free tier allows 5 requests a minute per model. DeepEval sends a metric's calls at
# once by default, so the first live run (4 Dec 2026) failed on that limit. Every model call now
# goes one at a time, at least MIN_INTERVAL_S apart, and a rate-limit reply is waited out and retried.
MIN_INTERVAL_S = float(os.getenv("EVAL_MIN_INTERVAL_S", "13"))
RETRIES = 3
_last_call = [0.0]


def _is_rate_limit(e: Exception) -> bool:
    text = f"{type(e).__name__} {e}"
    return "429" in text or "RESOURCE_EXHAUSTED" in text or "RateLimit" in text


def paced(fn, *args, sleep=None, clock=None, **kwargs):
    """Call fn at the free tier's pace; wait out and retry a rate-limit reply, up to RETRIES times.
    Any other error is raised at once, so it is reported, never hidden."""
    import time
    sleep = sleep or time.sleep
    clock = clock or time.monotonic
    for attempt in range(RETRIES + 1):
        wait = MIN_INTERVAL_S - (clock() - _last_call[0])
        if wait > 0:
            sleep(wait)
        _last_call[0] = clock()
        try:
            return fn(*args, **kwargs)
        except Exception as e:
            if not _is_rate_limit(e) or attempt == RETRIES:
                raise
            sleep(60)


def gemini_judge():
    """The judge model: Gemini through DeepEval's own integration, at the free tier's pace."""
    from deepeval.models import GeminiModel

    class PacedGeminiModel(GeminiModel):
        def generate(self, prompt, schema=None):
            return paced(super().generate, prompt, schema)

        async def a_generate(self, prompt, schema=None):
            return self.generate(prompt, schema)

    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not set: the DeepEval judge needs it (free tier is enough)")
    return PacedGeminiModel(model_name=os.getenv("JUDGE_MODEL", "gemini-3.6-flash"), api_key=key)


def default_metrics(judge):
    from deepeval.metrics import AnswerRelevancyMetric, FaithfulnessMetric

    return [AnswerRelevancyMetric(threshold=THRESHOLD, model=judge, include_reason=True, async_mode=False),
            FaithfulnessMetric(threshold=THRESHOLD, model=judge, include_reason=True, async_mode=False)]


def run_evaluation(answer=None, retrieve_fn=None, metrics_factory=None, cases=CASES) -> dict:
    """Answer every case, score it with each DeepEval metric, and return a summary.
    The three arguments exist so tests can run the suite without any model or network."""
    if answer is None:
        from src.llm_gateway import chat

        def answer(prompt):
            return paced(chat, [{"role": "user", "content": prompt}])
    if retrieve_fn is None:
        from src.rag.pipeline import retrieve as retrieve_fn
    if metrics_factory is None:
        judge = gemini_judge()

        def metrics_factory():
            return default_metrics(judge)

    rows = []
    for tc in cases:
        context = retrieve_fn(tc["query"])
        response = answer(f"Answer based only on this context:\n{' '.join(context)}\n\nQuestion: {tc['query']}")
        case = LLMTestCase(input=tc["query"], actual_output=response, retrieval_context=context)
        hits = [k for k in tc["expected_keywords"] if k in response.lower()]
        row = {"query": tc["query"], "keyword_coverage": len(hits) / len(tc["expected_keywords"]), "metrics": {}}
        for metric in metrics_factory():
            name = getattr(metric, "__name__", None) or type(metric).__name__
            if name in row["metrics"]:  # two metrics of one kind must not overwrite each other
                name = f"{name} {len(row['metrics']) + 1}"
            try:
                metric.measure(case)
                row["metrics"][name] = {"score": metric.score, "passed": metric.score >= metric.threshold,
                                        "reason": metric.reason}
            except Exception as e:  # reported, never replaced by a guessed score
                row["metrics"][name] = {"score": None, "passed": False, "error": f"{type(e).__name__}: {e}"[:300]}
        row["passed"] = all(m["passed"] for m in row["metrics"].values())
        rows.append(row)

    scores = [m["score"] for r in rows for m in r["metrics"].values() if m["score"] is not None]
    summary = {
        "cases": rows,
        "passed": sum(r["passed"] for r in rows),
        "total": len(rows),
        "mean_metric_score": round(sum(scores) / len(scores), 3) if scores else None,
        "errors": sum(1 for r in rows for m in r["metrics"].values() if m["score"] is None),
    }
    return summary


def print_summary(summary: dict) -> None:
    print("Evaluation suite (DeepEval metrics, Gemini judge)")
    print("=" * 50)
    for r in summary["cases"]:
        print(f"\nQuery: {r['query']}")
        print(f"  Keyword coverage: {r['keyword_coverage']:.2f}")
        for name, m in r["metrics"].items():
            shown = f"{m['score']:.2f}" if m["score"] is not None else "ERROR"
            print(f"  {name}: {shown} {'PASS' if m['passed'] else 'FAIL'}  {m.get('reason') or m.get('error', '')}"[:400])
    print(f"\nCases passed: {summary['passed']}/{summary['total']}")
    print(f"Mean metric score: {summary['mean_metric_score']}  Judge errors: {summary['errors']}")


if __name__ == "__main__":
    s = run_evaluation()
    print_summary(s)
    raise SystemExit(0 if s["passed"] == s["total"] and not s["errors"] else 1)
