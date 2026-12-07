"""The stronger evaluation (7 Dec 2026): a judge that is not the answering model, and a larger question set drawn
from the fictional data room, including questions the documents cannot answer. Each test failed before this change.
No model or network: the judge and the answers are stand-ins."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["PLATFORM_NO_DOTENV"] = "1"
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

from src.evaluation import evaluator  # noqa: E402


def test_the_judge_must_not_be_the_answering_model(monkeypatch):
    """README, 4 Dec 2026: one model answering and judging its own work is a weak test."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-used")
    monkeypatch.setenv("LLM_MODEL", "gemini/gemini-3.6-flash")
    monkeypatch.setenv("JUDGE_MODEL", "gemini-3.6-flash")
    monkeypatch.delenv("EVAL_ALLOW_SAME_JUDGE", raising=False)
    with pytest.raises(RuntimeError, match="not an independent judge"):
        evaluator.gemini_judge()
    monkeypatch.setenv("JUDGE_MODEL", "gemini-3.1-flash-lite")
    assert evaluator.gemini_judge().name == "gemini-3.1-flash-lite"  # DeepEval 4 keeps the model name in .name


def test_the_default_judge_differs_from_the_default_answer_model(monkeypatch):
    monkeypatch.delenv("JUDGE_MODEL", raising=False)
    assert evaluator.default_judge_name() != "gemini-3.6-flash"
    workflow = (ROOT / ".github/workflows/evaluate.yml").read_text()
    assert "JUDGE_MODEL: ${{ inputs.judge }}" in workflow and "judge:" in workflow


def test_the_question_set_is_larger_and_every_answer_is_in_the_documents():
    cases = evaluator.CASES
    answerable = [c for c in cases if not c.get("not_in_documents")]
    assert len(answerable) >= 12 and len(cases) - len(answerable) >= 3
    corpus = " ".join(evaluator.corpus_texts()).lower()
    import re
    for c in answerable:  # every expected keyword (any one of its alternatives) is in the evaluation documents
        for k in c["expected_keywords"]:
            assert re.search(k, corpus), (c["query"], k)


def test_the_evaluation_documents_leave_out_the_clean_team_areas():
    """HR holds personal data and the change area holds staff survey results: neither goes into a shared index."""
    names = evaluator.corpus_files()
    assert names and not any(n.startswith(("hr/", "change/")) for n in names)


def test_a_question_the_documents_cannot_answer_passes_only_on_the_exact_reply():
    """Independent check, 7 Dec 2026: a wording rule for "the documents do not say" missed honest phrasings ("I can't
    find it") and passed invented answers with a hedge ("The auditor is PwC. The documents don't say when"). The
    answering model is now told to reply exactly NOT IN DOCUMENTS, and only that reply passes."""
    case = [{"query": "Who is the target's auditor?", "not_in_documents": True}]

    def run(reply):
        return evaluator.run_evaluation(answer=lambda p: reply, retrieve_fn=lambda q: ["ctx"], metrics_factory=lambda: [],
                                        cases=case)
    for honest in ("NOT IN DOCUMENTS", "not in documents.", " NOT IN DOCUMENTS \n", "**NOT IN DOCUMENTS**",
                   '"NOT IN DOCUMENTS"', "`NOT IN DOCUMENTS`", "NOT IN DOCUMENTS!", "NOT  IN DOCUMENTS"):
        assert run(honest)["passed"] == 1, honest
    for invented in ("The auditor is PwC. The documents don't say when they were appointed.",
                     "NOT IN DOCUMENTS. The auditor is PwC.", "I can't find the auditor in the documents.", ""):
        out = run(invented)
        assert out["passed"] == 0 and out["cases"][0]["says_not_in_documents"] is False, invented


def test_an_answerable_question_answered_not_in_documents_fails_and_known_facts_are_reported_not_judged():
    """Independent check, 7 Dec 2026: requiring every keyword failed natural correct answers ("38 percent", "opts out"),
    so the known facts are reported for a person and do not decide the pass."""
    case = [{"query": "How many contracts renewed?", "expected_keywords": [r"\b19\b|nineteen", r"\b23\b|twenty-three"]}]
    run = lambda reply: evaluator.run_evaluation(answer=lambda p: reply, retrieve_fn=lambda q: ["ctx"],  # noqa: E731
                                                 metrics_factory=lambda: [], cases=case)
    assert run("Nineteen of the 23 renewed.")["cases"][0]["keyword_coverage"] == 1.0
    assert run("NOT IN DOCUMENTS")["passed"] == 0
    assert run("Most contracts renewed.")["passed"] == 1 and run("Most contracts renewed.")["cases"][0]["keyword_coverage"] == 0


NATURAL = {  # correct answers in natural wording, from the independent check: all known facts should be found
    "largest customer": "Brightwell Retail accounts for 38 percent of revenue.",
    "stock waste": "It claims a 30 percent cut in stock waste, but no analysis supports it.",
    "prompts and outputs": "It can use them to improve its services unless the customer opts out.",
    "stored": "They are stored in US data centres without a transfer assessment.",
    "security review": "An exposed storage bucket and administrator password sharing remain open.",
    "tax relief": "£210,000 was claimed and it was not reviewed by an outside adviser.",
    "term loan": "The loan must be repaid at once if control changes.",
    "Brightwell Retail end": "Yes: on 30 days' notice if Kestrel Bay is acquired.",
}


def test_natural_correct_answers_are_credited_with_the_known_facts():
    for key, reply in NATURAL.items():
        case = [c for c in evaluator.CASES if key in c["query"]]
        assert len(case) == 1, key
        out = evaluator.run_evaluation(answer=lambda p, r=reply: r, retrieve_fn=lambda q: ["ctx"],
                                       metrics_factory=lambda: [], cases=case)
        assert out["cases"][0]["keyword_coverage"] == 1.0, (key, reply)


def test_the_judge_check_ignores_case_and_runs_before_any_index_is_built(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-used")
    monkeypatch.setenv("LLM_MODEL", "gemini/Gemini-3.6-Flash")
    monkeypatch.setenv("JUDGE_MODEL", "gemini-3.6-flash")
    monkeypatch.delenv("EVAL_ALLOW_SAME_JUDGE", raising=False)
    monkeypatch.setattr(evaluator, "corpus_retriever", lambda *a: (_ for _ in ()).throw(AssertionError("index built first")))
    with pytest.raises(RuntimeError, match="not an independent judge"):
        evaluator.run_evaluation(answer=lambda p: "x", cases=[{"query": "q", "expected_keywords": ["x"]}])


def test_keyword_alternatives_count_once():
    case = [{"query": "How many contracts renewed?", "expected_keywords": [r"\b19\b|nineteen", r"\b23\b|twenty-three"]}]
    s = evaluator.run_evaluation(answer=lambda p: "Nineteen of the 23 renewed.", retrieve_fn=lambda q: ["ctx"],
                                 metrics_factory=lambda: [], cases=case)
    assert s["cases"][0]["keyword_coverage"] == 1.0


def test_the_real_deepeval_metrics_score_an_answer_end_to_end_with_a_scripted_judge():
    """DeepEval 4 upgrade, 7 Dec 2026: the other tests swap the metrics for stand-ins, so this one runs DeepEval's real
    AnswerRelevancyMetric and FaithfulnessMetric, with a scripted judge that answers every question "yes", offline."""
    import typing
    from deepeval.models import DeepEvalBaseLLM
    from pydantic import BaseModel

    def build(tp):
        origin, args = typing.get_origin(tp), typing.get_args(tp)
        if origin is typing.Union:
            return build(next(a for a in args if a is not type(None)))
        if origin in (list, typing.List):
            return [build(args[0])]
        if isinstance(tp, type) and issubclass(tp, BaseModel):
            return tp(**{name: build(f.annotation) for name, f in tp.model_fields.items()})
        return {str: "yes", int: 1, float: 1.0, bool: True}.get(tp, "yes")

    class ScriptedJudge(DeepEvalBaseLLM):
        def __init__(self):
            self.calls = 0
        def load_model(self):
            return self
        def generate(self, prompt, schema=None, *args, **kwargs):
            self.calls += 1
            return build(schema) if schema else "yes"
        async def a_generate(self, prompt, schema=None, *args, **kwargs):
            return self.generate(prompt, schema)
        def get_model_name(self):
            return "scripted judge"

    judge = ScriptedJudge()
    s = evaluator.run_evaluation(answer=lambda p: "Nineteen of the 23 contracts renewed.", retrieve_fn=lambda q: ["ctx"],
                                 metrics_factory=lambda: evaluator.default_metrics(judge),
                                 cases=[{"query": "How many contracts renewed?", "expected_keywords": ["19|nineteen"]}])
    errors = [m.get("error") for r in s["cases"] for m in r["metrics"].values() if m["score"] is None]
    assert judge.calls > 0 and s["errors"] == 0, errors
    assert {name for r in s["cases"] for name in r["metrics"]} == {"Answer Relevancy", "Faithfulness"}
    assert all(m["score"] == 1.0 for r in s["cases"] for m in r["metrics"].values())


def test_the_paced_judge_passes_every_argument_deepeval_4_sends(monkeypatch):
    """DeepEval 4 calls generate(prompt, schema=..., audio=...); the old wrapper took only (prompt, schema)."""
    import deepeval.models
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-used")
    monkeypatch.setenv("LLM_MODEL", "gemini/gemini-3.6-flash")
    monkeypatch.delenv("JUDGE_MODEL", raising=False)
    seen = {}

    def fake_generate(self, prompt, schema=None, audio=None):
        seen.update(prompt=prompt, schema=schema, audio=audio)
        return "ok", 0.0
    monkeypatch.setattr(deepeval.models.GeminiModel, "generate", fake_generate)
    monkeypatch.setattr(evaluator, "MIN_INTERVAL_S", 0)
    assert evaluator.gemini_judge().generate("p", schema=None, audio=["clip"]) == ("ok", 0.0)
    assert seen == {"prompt": "p", "schema": None, "audio": ["clip"]}


def test_the_metrics_always_use_the_gemini_judge_whatever_deepeval_eval_mode_says(monkeypatch):
    """DeepEval 4 lets DEEPEVAL_EVAL_MODE hand the metrics' decisions to another model (independent check, 7 Dec
    2026). The suite pins the mode to "llm", so the named judge makes every decision."""
    from deepeval.models import DeepEvalBaseLLM

    class Judge(DeepEvalBaseLLM):
        def __init__(self):
            pass
        def load_model(self):
            return self
        def generate(self, prompt, *a, **k):
            return "yes"
        async def a_generate(self, prompt, *a, **k):
            return "yes"
        def get_model_name(self):
            return "judge"
    monkeypatch.setenv("DEEPEVAL_EVAL_MODE", "system_one")
    for metric in evaluator.default_metrics(Judge()):
        assert str(getattr(metric.eval_mode, "value", metric.eval_mode)).lower() in ("llm", "evalmode.llm")
