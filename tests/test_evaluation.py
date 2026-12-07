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
    assert evaluator.gemini_judge().model_name == "gemini-3.1-flash-lite"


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
