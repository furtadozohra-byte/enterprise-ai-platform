"""Pinned MCP tool definitions (OWASP ASI04, agentic supply chain; Attack Lab A15).

An MCP server tells the client what each tool is called, what it says it does and what it takes. A compromised
or swapped server can change any of that at run time (a "rug pull"): a new tool, a reworded description that
smuggles instructions to the model, a dropped read-only label. So the client pins the definitions it approved:
every call lists the server's tools first and refuses to go on if they differ from tool_manifest.json.

Re-approve after a deliberate change: python -m src.mcp_server.manifest --write (then review the diff).
"""
import hashlib
import json
import sys
from pathlib import Path

MANIFEST = Path(__file__).with_name("tool_manifest.json")


class ToolManifestMismatch(RuntimeError):
    """The MCP server's tools are not the ones that were approved."""


def _plain(value):
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json", by_alias=True, exclude_none=True)
    return value


def describe(tools) -> dict:
    """Tool name -> fingerprint of everything the server says about it."""
    out = {}
    for t in tools:
        t = _plain(t)
        body = {k: t.get(k) for k in ("name", "description", "inputSchema", "annotations")}
        out[str(t.get("name"))] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    return out


def check(tools, manifest: dict | None = None) -> list:
    """Every difference from the approved manifest: added, removed or changed tools. Empty means it matches."""
    if manifest is None:
        try:
            manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return ["no approved tool manifest found"]
    served = describe(tools)
    problems = [f"new tool '{n}' that was never approved" for n in served if n not in manifest]
    problems += [f"approved tool '{n}' is missing" for n in manifest if n not in served]
    problems += [f"tool '{n}' has changed since it was approved" for n in served if n in manifest and served[n] != manifest[n]]
    return problems


async def served_tools():
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    root = Path(__file__).resolve().parents[2]
    params = StdioServerParameters(command=sys.executable, args=[str(root / "src/mcp_server/server.py")], cwd=str(root))
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            return (await session.list_tools()).tools


if __name__ == "__main__":
    import asyncio

    tools = asyncio.run(served_tools())
    if "--write" in sys.argv:
        MANIFEST.write_text(json.dumps(describe(tools), indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Approved {len(tools)} tools: {MANIFEST}")
    else:
        problems = check(tools)
        print("\n".join(problems) or "Tool definitions match the approved manifest")
        sys.exit(1 if problems else 0)
