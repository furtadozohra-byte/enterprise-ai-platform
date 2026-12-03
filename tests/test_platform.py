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


def test_mcp_server_lists_its_three_read_only_tools_over_the_real_protocol():
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def tools():
        params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "src/mcp_server/server.py")], cwd=str(ROOT))
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return (await session.list_tools()).tools

    listed = asyncio.run(asyncio.wait_for(tools(), timeout=60))
    assert sorted(t.name for t in listed) == ["analyze_document", "governance_check", "search_knowledge_base"]
    assert all(t.annotations and t.annotations.read_only_hint for t in listed)


def test_final_report_carries_the_compliance_note():
    from src.workflows.ma_workflow_mcp import final_report_node

    out = final_report_node({"recommendation": "PROCEED", "mcp_tool_calls": [], "current_step": "governance_complete"})
    assert "Compliance Note (UK)" in out["messages"][0].content


def test_guardrails_block_known_bad_requests():
    from src.guardrails.guardrails import check_input_safety

    assert check_input_safety("insider trading scheme")["safe"] is False
