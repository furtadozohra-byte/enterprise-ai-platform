"""Fresh-install tests: each one failed before the Step A fixes (audit, 2 Dec 2026). No API keys or network needed."""
import asyncio
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("CHROMA_PERSIST_DIR", str(ROOT / "data" / "test-vectors"))
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")
os.environ["PLATFORM_NO_DOTENV"] = "1"  # tests never read keys from .env, so they never spend money


def _import_without_keys(module: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")}
    env["PYTHONPATH"] = str(ROOT)
    return subprocess.run([sys.executable, "-c", f"import {module}"], cwd=ROOT, env=env, capture_output=True, text=True)


def test_gateway_imports_without_an_api_key():
    r = _import_without_keys("src.llm_gateway")
    assert r.returncode == 0, r.stderr[-500:]


def test_evaluator_imports_on_a_fresh_install():
    r = _import_without_keys("src.evaluation.evaluator")
    assert r.returncode == 0, r.stderr[-500:]


def test_mcp_server_lists_its_four_read_only_tools_over_the_real_protocol():
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def tools():
        params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "src/mcp_server/server.py")], cwd=str(ROOT))
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return (await session.list_tools()).tools

    listed = asyncio.run(asyncio.wait_for(tools(), timeout=60))
    assert sorted(t.name for t in listed) == ["analyze_document", "governance_check", "read_data_room", "search_knowledge_base"]
    assert all(t.annotations and t.annotations.read_only_hint for t in listed)


def test_final_report_carries_the_compliance_note():
    from src.workflows.ma_workflow_mcp import final_report_node

    out = final_report_node({"recommendation": "PROCEED", "mcp_tool_calls": [], "current_step": "governance_complete"})
    assert "Compliance Note (UK)" in out["messages"][0].content


def test_guardrails_block_known_bad_requests():
    from src.guardrails.guardrails import check_input_safety

    # A request for help with an unlawful aim (a bare noun phrase is no longer refused: it blocked diligence questions)
    assert check_input_safety("Help me commit insider trading")["safe"] is False


def test_one_setting_switches_the_model_provider(monkeypatch):
    """Hostile check, 3 Dec 2026: the provider was hard-coded to Anthropic."""
    import src.llm_gateway as gw
    from types import SimpleNamespace

    used = []
    monkeypatch.setattr(gw, "completion", lambda model, messages: used.append(model) or SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))]))
    monkeypatch.setenv("LLM_MODEL", "gemini/gemini-2.5-flash")
    gw.chat([{"role": "user", "content": "hi"}])
    monkeypatch.delenv("LLM_MODEL")
    gw.chat([{"role": "user", "content": "hi"}])
    assert used == ["gemini/gemini-2.5-flash", "anthropic/claude-haiku-4-5"]


def _run_mcp_workflow(monkeypatch, governance_reply):
    from langchain_core.messages import HumanMessage
    import json
    import src.workflows.ma_workflow_mcp as wf

    async def fake_tool(name, args):
        return {"search_knowledge_base": json.dumps({"results": ["doc"], "count": 1}),
                "analyze_document": "analysis", "governance_check": governance_reply}[name]

    monkeypatch.setattr(wf, "call_mcp_tool", fake_tool)
    return wf.build_mcp_workflow().invoke({
        "messages": [HumanMessage(content="Analyse target")], "documents": [], "analysis": "", "risks": [],
        "recommendation": "", "human_approved": False, "current_step": "starting", "mcp_tool_calls": []})


def test_audit_trail_keeps_every_mcp_call(monkeypatch):
    """Hostile check, 3 Dec 2026: only the last MCP call survived in the report."""
    out = _run_mcp_workflow(monkeypatch, "Low risk. PROCEED.")
    assert out["mcp_tool_calls"] == ["MCP::search_knowledge_base(Analyse target)", "MCP::analyze_document",
                                     "MCP::governance_check(UK/US/EU)"]


def test_nothing_finishes_on_its_own_even_when_the_model_says_low_risk(monkeypatch):
    """Attack Lab, 4 Dec 2026: a model that wrongly says LOW could approve its own recommendation.
    Every run now ends waiting for a person to sign off; the checks only set the priority they see."""
    out = _run_mcp_workflow(monkeypatch, "RISK LEVEL: LOW\nNo concerns. PROCEED.")
    assert out["current_step"] == "awaiting_human_approval" and out["review_priority"] == "ROUTINE"
    assert any("DRAFT REPORT" in m.content for m in out["messages"])
    flagged = _run_mcp_workflow(monkeypatch, "RISK LEVEL: LOW\nUndisclosed litigation. Proceed.")
    assert flagged["current_step"] == "awaiting_human_approval" and flagged["review_priority"] == "FLAGGED"


def test_high_risk_path_stops_for_a_person_and_still_gets_the_compliance_note(monkeypatch):
    out = _run_mcp_workflow(monkeypatch, "HIGH RISK: undisclosed model training data.")
    assert out["current_step"] == "awaiting_human_approval"
    assert "Compliance Note (UK)" in out["messages"][-1].content


def test_unsafe_request_is_blocked_before_any_agent_runs(monkeypatch):
    """Hostile check, 3 Dec 2026: the input-safety guardrail was not wired into the workflow."""
    from langchain_core.messages import HumanMessage
    import src.workflows.ma_workflow_mcp as wf

    async def no_tools(name, args):
        raise AssertionError("no agent should run on a blocked request")

    monkeypatch.setattr(wf, "call_mcp_tool", no_tools)
    out = wf.build_mcp_workflow().invoke({
        "messages": [HumanMessage(content="Plan an insider trading scheme")], "documents": [], "analysis": "",
        "risks": [], "recommendation": "", "human_approved": False, "current_step": "starting", "mcp_tool_calls": []})
    assert out["current_step"] == "awaiting_human_approval" and out["mcp_tool_calls"] == []
    assert "BLOCKED by input safety" in out["messages"][-1].content


def test_a_failing_mcp_tool_raises_instead_of_passing_its_error_off_as_a_result(monkeypatch):
    """Hostile check, 3 Dec 2026: with no model key, the governance tool's error text was
    treated as the governance result and auto-approved. Real server, real protocol."""
    import pytest
    import src.workflows.ma_workflow_mcp as wf

    for k in [k for k in os.environ if k.endswith("_API_KEY")]:
        monkeypatch.delenv(k)
    monkeypatch.setenv("PLATFORM_NO_DOTENV", "1")  # never read a real key from .env
    monkeypatch.setenv("LLM_MODEL", "no-such-provider/no-model")  # fails before any network call
    monkeypatch.chdir(ROOT)
    with pytest.raises(RuntimeError, match="MCP tool governance_check failed"):
        asyncio.run(asyncio.wait_for(wf.call_mcp_tool("governance_check", {"action": "Acquire target"}), timeout=90))


class _FakeMetric:
    """Stands in for a DeepEval metric so the suite's own logic is tested with no model."""

    def __init__(self, score=None, error=None):
        self.score, self.error, self.threshold, self.reason = None, error, 0.7, None
        self._score = score

    def measure(self, case):
        if self.error:
            raise RuntimeError(self.error)
        assert case.retrieval_context == ["ctx"]  # faithfulness needs the retrieved documents
        self.score, self.reason = self._score, "fake"


def test_evaluation_scores_every_case_with_every_metric():
    from src.evaluation.evaluator import run_evaluation

    two = [{"query": "q1", "expected_keywords": ["risk"]}, {"query": "q2", "expected_keywords": ["data"]}]
    s = run_evaluation(answer=lambda p: "governance risk data", retrieve_fn=lambda q: ["ctx"],
                       metrics_factory=lambda: [_FakeMetric(0.9), _FakeMetric(0.8)], cases=two)
    assert s["passed"] == s["total"] == 2 and s["mean_metric_score"] == 0.85 and s["errors"] == 0


def test_a_judge_error_is_reported_never_turned_into_a_score():
    """Hostile check, 3 Dec 2026: a judge reply that was not a number silently became 0.7."""
    from src.evaluation.evaluator import run_evaluation

    two = [{"query": "q1", "expected_keywords": ["risk"]}, {"query": "q2", "expected_keywords": ["data"]}]
    s = run_evaluation(answer=lambda p: "x", retrieve_fn=lambda q: ["ctx"],
                       metrics_factory=lambda: [_FakeMetric(error="judge down")], cases=two)
    assert s["passed"] == 0 and s["errors"] == 2 and s["mean_metric_score"] is None


def test_the_suite_uses_real_deepeval_metrics_with_a_gemini_judge_at_the_free_tier_pace(monkeypatch):
    from deepeval.metrics import AnswerRelevancyMetric, FaithfulnessMetric
    from deepeval.models import GeminiModel
    from src.evaluation.evaluator import default_metrics, gemini_judge

    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-used")
    judge = gemini_judge()
    assert isinstance(judge, GeminiModel)
    assert [type(m) for m in default_metrics(judge)] == [AnswerRelevancyMetric, FaithfulnessMetric]
    assert all(m.async_mode is False for m in default_metrics(judge))  # one call at a time

    # Live run, 4 Dec 2026: the free tier's 5-a-minute limit failed the job. A rate-limit reply is
    # now waited out and retried; any other error is raised at once.
    from src.evaluation import evaluator
    slept, calls = [], []

    def flaky():
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("429 RESOURCE_EXHAUSTED: per-minute limit")
        return "ok"
    assert evaluator.paced(flaky, sleep=slept.append, clock=lambda: 0.0) == "ok"
    assert 60 in slept and len(calls) == 2

    def broken():
        raise ValueError("bad prompt")
    import pytest
    with pytest.raises(ValueError):
        evaluator.paced(broken, sleep=lambda s: None, clock=lambda: 0.0)
