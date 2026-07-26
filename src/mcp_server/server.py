import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp import types
from src.rag.pipeline import retrieve, ingest_documents
from src.llm_gateway import chat
import asyncio
import json

app = Server("enterprise-ai-platform")

@app.list_tools()
async def list_tools() -> list[types.Tool]:
    """Register tools that AI agents can discover and call."""
    return [
        types.Tool(
            name="search_knowledge_base",
            description="Search enterprise knowledge base using semantic search",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"}
                },
                "required": ["query"]
            }
        ),
        types.Tool(
            name="analyze_document",
            description="Analyze a document and extract key insights",
            inputSchema={
                "type": "object",
                "properties": {
                    "content": {"type": "string", "description": "Document content"},
                    "focus": {"type": "string", "description": "What to focus on"}
                },
                "required": ["content"]
            }
        ),
        types.Tool(
            name="governance_check",
            description="Run AI governance checks on a proposed action",
            inputSchema={
                "type": "object",
                "properties": {
                    "action": {"type": "string", "description": "Action to evaluate"},
                    "jurisdiction": {"type": "string", "description": "Legal jurisdiction"}
                },
                "required": ["action"]
            }
        )
    ]

@app.call_tool()
async def call_tool(name: str, arguments: dict):
    """Execute tools when called by AI agents."""
    if name == "search_knowledge_base":
        results = retrieve(arguments["query"])
        return [types.TextContent(
            type="text",
            text=json.dumps({"results": results, "count": len(results)})
        )]
    elif name == "analyze_document":
        focus = arguments.get("focus", "key insights and risks")
        response = chat([{
            "role": "user",
            "content": f"Analyse focusing on {focus}:\n\n{arguments['content']}"
        }])
        return [types.TextContent(type="text", text=response)]
    elif name == "governance_check":
        jurisdiction = arguments.get("jurisdiction", "UK")
        response = chat([{
            "role": "user",
            "content": f"Governance check for {jurisdiction}:\n\n{arguments['action']}\n\nProvide: risk level, concerns, recommendations."
        }])
        return [types.TextContent(type="text", text=response)]

async def main():
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())

if __name__ == "__main__":
    print("MCP Server running with 3 enterprise tools:")
    print("  - search_knowledge_base")
    print("  - analyze_document")
    print("  - governance_check")
    asyncio.run(main())
