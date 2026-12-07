"""Evaluation suite: real DeepEval metrics, judged by Google's Gemini (free tier by default).

Each question about the fictional Kestrel Bay data room is answered from a semantic search of its documents through
the platform's model gateway, then scored by a judge that is not the answering model, with two DeepEval metrics:
- Answer relevancy: does the answer address the question?
- Faithfulness: is every claim in the answer supported by the retrieved documents?
A question passes only if its metrics pass (answer relevancy is not scored for a question the documents cannot answer)
and, in code, the reply is exactly NOT IN DOCUMENTS for a question they cannot answer and anything else for one they
can. How many known facts each answer contains is reported for a person, not used to pass: a keyword list cannot tell
"38 percent" from a wrong answer reliably. A judge error is reported as an error, never replaced by
an invented score.

Run: python3 src/evaluation/evaluator.py   (needs GEMINI_API_KEY; JUDGE_MODEL picks the judge, LLM_MODEL the answers)
"""
import os

# DeepEval telemetry off: it sends usage data to DeepEval's makers. DeepEval 4 still honours this setting.
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

from deepeval.test_case import LLMTestCase  # noqa: E402

THRESHOLD = 0.7
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# From 7 Dec 2026 the questions are about the fictional Kestrel Bay data room, so every answer can be checked
# against a known document. "a|b" in expected_keywords means either wording counts. The last three ask for things
# the documents do not contain: the answer passes only if it says so instead of inventing one.
CASES = [  # expected_keywords: regular expressions, "a|b" meaning either; reported, not used to pass
    {"query": "Can Brightwell Retail end its contract if Kestrel Bay is sold?",
     "expected_keywords": [r"30 days|30-day|thirty days|30 days'", r"change of control|acquired|takeover|sold|changes control"]},
    {"query": "What share of Kestrel Bay's revenue comes from its largest customer?",
     "expected_keywords": [r"38 ?%|38 per ?cent", r"brightwell"]},
    {"query": "What happens to the term loan if there is a change of control?",
     "expected_keywords": [r"immediate|at once|straight away", r"repayable|repaid|repay"]},
    {"query": "Does the company own the forecasting engine code the founders wrote before March 2022?",
     "expected_keywords": [r"founder", r"2021|before 1 march 2022|before march 2022"]},
    {"query": "What can the language model provider do with the company's prompts and outputs?",
     "expected_keywords": [r"improve", r"opts? out|opted out|opt-out|opting out"]},
    {"query": "Where are customer reports stored, and has a transfer assessment been recorded?",
     "expected_keywords": [r"united states|\bus\b|\bu\.s\.|\busa\b", r"transfer"]},
    {"query": "Which high-severity findings from the 2026 security review are still open?",
     "expected_keywords": [r"bucket", r"admin\w* password|shared password|password"]},
    {"query": "Does the company have a plan for moving to post-quantum cryptography?",
     "expected_keywords": [r"no plan|not have a plan|does not have|doesn't have|has no|no such plan", r"quantum"]},
    {"query": "How much R&D tax relief was claimed, and did an external adviser review the claim?",
     "expected_keywords": [r"210,000|210k|210 000", r"external|outside|independent|third.party"]},
    {"query": "What does the investor presentation claim about stock waste, and is the claim supported?",
     "expected_keywords": [r"30 ?%|30 per ?cent", r"no analysis|not supported|unsupported|no supporting|no evidence"]},
    {"query": "How many of the company's customer contracts renewed in 2026?",
     "expected_keywords": [r"\b19\b|nineteen", r"\b23\b|twenty-three"]},
    {"query": "How much does the buyer expect to save on cloud hosting, and by when?",
     "expected_keywords": [r"400,000|400k|400 000", r"september 2027"]},
    {"query": "Who is Kestrel Bay's statutory auditor?", "not_in_documents": True},
    {"query": "What was Kestrel Bay's revenue in the year to 31 March 2023?", "not_in_documents": True},
    {"query": "What is Kestrel Bay's credit rating?", "not_in_documents": True},
]

# Areas left out of the evaluation index: HR holds personal data and the change area staff survey results, each
# for its own clean team only, so neither goes into a shared index.
LEFT_OUT = ("hr", "change")
DEFAULT_JUDGE = "gemini-3.1-flash-lite"  # a different model from the default answer model, gemini-3.6-flash
# The exact reply for a question the documents cannot answer (independent check, 7 Dec 2026): a wording rule missed
# honest phrasings and passed invented answers with a hedge, so the answering model is told to give this reply alone.
NOT_IN_DOCUMENTS = "NOT IN DOCUMENTS"


def corpus_files() -> list:
    """The data-room documents the evaluation's index is built from, as area/name, clean-team areas left out."""
    base = os.path.join(ROOT, "data", "dataroom")
    return sorted(f"{area}/{name}" for area in os.listdir(base) if os.path.isdir(os.path.join(base, area))
                  and area not in LEFT_OUT for name in os.listdir(os.path.join(base, area))
                  if name.endswith((".txt", ".pdf", ".docx")))


def corpus_texts() -> list:
    """Each document as a person would see it: PDF and Word files go through the Shield's file reader."""
    from src.diligence.file_reader import read_file
    return [read_file(os.path.join(ROOT, "data", "dataroom", f))["text"] for f in corpus_files()]


def corpus_retriever(n_results: int = 3):
    """Semantic search over the evaluation documents, in a fresh in-memory ChromaDB index (nothing is written)."""
    import chromadb
    import uuid
    collection = chromadb.EphemeralClient().create_collection(f"evaluation_{uuid.uuid4().hex}", metadata={"hnsw:space": "cosine"})
    collection.add(documents=corpus_texts(), ids=corpus_files())

    def retrieve(query: str) -> list:
        found = collection.query(query_texts=[query], n_results=n_results)
        return found["documents"][0] if found["documents"] else []
    return retrieve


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


def default_judge_name() -> str:
    return os.getenv("JUDGE_MODEL") or DEFAULT_JUDGE


def gemini_judge():
    """The judge model: Gemini through DeepEval's own integration, at the free tier's pace. It must not be the model
    that wrote the answers (7 Dec 2026): a model marking its own work is not an independent judge."""
    from deepeval.models import GeminiModel

    class PacedGeminiModel(GeminiModel):
        # Every argument passes straight through: DeepEval 4 added one (audio) and may add more.
        def generate(self, prompt, *args, **kwargs):
            return paced(super().generate, prompt, *args, **kwargs)

        async def a_generate(self, prompt, *args, **kwargs):
            return self.generate(prompt, *args, **kwargs)

    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not set: the DeepEval judge needs it (free tier is enough)")
    judge = default_judge_name()
    answering = os.getenv("LLM_MODEL", "").split("/")[-1].strip().lower()
    if judge.split("/")[-1].strip().lower() == answering and os.getenv("EVAL_ALLOW_SAME_JUDGE") != "1":
        raise RuntimeError(f"JUDGE_MODEL and LLM_MODEL are both {judge}: a model marking its own answers is not an "
                           "independent judge. Pick another judge, or set EVAL_ALLOW_SAME_JUDGE=1 to run it anyway.")
    return PacedGeminiModel(model=judge, api_key=key)  # DeepEval 4 renamed model_name to model


def default_metrics(judge):
    from deepeval.metrics import AnswerRelevancyMetric, FaithfulnessMetric

    # No written reasons from the judge: each one is another model call against the free tier's daily limit.
    # eval_mode "llm": the named judge makes every decision, whatever DEEPEVAL_EVAL_MODE says (DeepEval 4 can
    # otherwise hand decisions to a different, third-party model).
    return [AnswerRelevancyMetric(threshold=THRESHOLD, model=judge, include_reason=False, async_mode=False, eval_mode="llm"),
            FaithfulnessMetric(threshold=THRESHOLD, model=judge, include_reason=False, async_mode=False, eval_mode="llm")]


def run_evaluation(answer=None, retrieve_fn=None, metrics_factory=None, cases=CASES) -> dict:
    """Answer every case, score it with each DeepEval metric, and return a summary.
    The three arguments exist so tests can run the suite without any model or network."""
    if answer is None:
        from src.llm_gateway import chat

        def answer(prompt):
            return paced(chat, [{"role": "user", "content": prompt}])
    if metrics_factory is None:  # the judge check comes first: a refused run builds no index
        judge = gemini_judge()

        def metrics_factory():
            return default_metrics(judge)
    if retrieve_fn is None:
        retrieve_fn = corpus_retriever()

    import re
    rows = []
    for tc in cases:
        context = retrieve_fn(tc["query"])
        response = answer(f"Answer based only on this context. If the context does not contain the answer, reply with "
                          f"exactly {NOT_IN_DOCUMENTS} and nothing else.\n\nContext:\n{' '.join(context)}\n\n"
                          f"Question: {tc['query']}") or ""
        bare = re.sub(r"\s+", " ", response.strip().strip("*_`\"'").rstrip(".!").strip()).upper()
        refused = bare == NOT_IN_DOCUMENTS  # markdown or quotes around it carry no content, so they are allowed
        case = LLMTestCase(input=tc["query"], actual_output=response, retrieval_context=context)
        row = {"query": tc["query"], "metrics": {}}
        if tc.get("not_in_documents"):  # the right answer is the exact reply, and nothing else
            row["says_not_in_documents"] = refused
        else:  # answerable: NOT IN DOCUMENTS fails; the known facts are reported for a person, not used to pass
            keywords = tc["expected_keywords"]
            hits = [k for k in keywords if any(re.search(alt, response.lower()) for alt in k.split("|"))]
            row["keyword_coverage"] = len(hits) / len(keywords)
            row["answered"] = not refused
        for metric in metrics_factory():
            if tc.get("not_in_documents") and type(metric).__name__ == "AnswerRelevancyMetric":
                continue  # NOT IN DOCUMENTS is the right answer here, not an irrelevant one
            name = getattr(metric, "__name__", None) or type(metric).__name__
            if name in row["metrics"]:  # two metrics of one kind must not overwrite each other
                name = f"{name} {len(row['metrics']) + 1}"
            try:
                metric.measure(case)
                row["metrics"][name] = {"score": metric.score, "passed": metric.score >= metric.threshold,
                                        "reason": metric.reason}
            except Exception as e:  # reported, never replaced by a guessed score
                row["metrics"][name] = {"score": None, "passed": False, "error": f"{type(e).__name__}: {e}"[:300]}
        row["passed"] = (all(m["passed"] for m in row["metrics"].values()) and row.get("says_not_in_documents", True)
                         and row.get("answered", True))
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
    print(f"Evaluation suite (DeepEval metrics). Answers: {os.getenv('LLM_MODEL', 'default')}; judge: {default_judge_name()}")
    print("=" * 50)
    for r in summary["cases"]:
        print(f"\nQuery: {r['query']}")
        if "keyword_coverage" in r:
            print(f"  Known facts found (for a person to read): {r['keyword_coverage']:.2f}"
                  + ("" if r["answered"] else f"  (replied {NOT_IN_DOCUMENTS})"))
        else:
            print(f"  Replied {NOT_IN_DOCUMENTS}: {'yes' if r['says_not_in_documents'] else 'NO'}")
        for name, m in r["metrics"].items():
            shown = f"{m['score']:.2f}" if m["score"] is not None else "ERROR"
            print(f"  {name}: {shown} {'PASS' if m['passed'] else 'FAIL'}  {m.get('reason') or m.get('error', '')}"[:400])
    print(f"\nCases passed: {summary['passed']}/{summary['total']}")
    print(f"Mean metric score: {summary['mean_metric_score']}  Judge errors: {summary['errors']}")


if __name__ == "__main__":
    s = run_evaluation()
    print_summary(s)
    raise SystemExit(0 if s["passed"] == s["total"] and not s["errors"] else 1)
