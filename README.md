# M&A AI Governance Platform

A working, tested, vendor-agnostic agentic AI platform for M&A governance, built on an enterprise AI stack. Built to show end-to-end capability across orchestration, RAG, MCP, observability, evaluation, and CI/CD.

![M&A AI Governance Platform architecture](docs/architecture.png)

_Diagram updated 3 Dec 2026 to match the code. Its source is docs/source/architecture.html._

## Architecture
Companion builds, built separately: **Project Riverbank** (19-agent M&A governance, Azure AI Foundry) and **Delivery Operating Model** (9-agent M&A delivery, Azure AI Foundry). Total across three builds: **32 unique agents** (19 + 9 + 5, with one agent shared between Riverbank and the Delivery Operating Model).

## Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Orchestration | LangGraph | Multi-agent workflow with conditional routing |
| LLM Gateway | LiteLLM | Vendor-agnostic model routing: one setting (`LLM_MODEL`) picks the provider |
| Vector DB | ChromaDB | Semantic document retrieval |
| RAG | LangChain text splitter + ChromaDB | Document chunking, embedding and retrieval |
| Tool Protocol | MCP (MCP Python SDK 2.3) | Universal agent tool standard |
| State | LangGraph state | Context passed between agents within a run (no long-term memory yet) |
| Guardrails | Custom | Input-safety gate before the agents (MCP workflow) + jurisdiction compliance notes |
| Observability | Langfuse | An event for every agent step, with status (and timing on success) |
| Evaluation | DeepEval (Gemini judge) | Answer relevancy and faithfulness metrics, plus keyword coverage |
| Containerisation | Docker | Environment consistency |
| CI/CD | GitHub Actions | Automated tests and Docker build |

## Key Features

- **Vendor agnostic**: switch between Claude, GPT-4o, Gemini or Azure OpenAI by changing one setting, `LLM_MODEL`, via LiteLLM
- **MCP integration**: a working MCP server with 3 registered enterprise tools, all marked read-only, called by the LangGraph agents over the MCP protocol. If the server is unavailable or a tool returns an error, the agents fall back to direct calls, and the audit trail records which route each call took
- **Input-safety gate** (MCP workflow): requests matching blocked patterns (for example insider trading) go straight to human review before any agent runs
- **Human-in-the-loop** (MCP workflow): a recommendation containing STOP or HIGH RISK, or a blocked request, ends the run at a human-review step for a person to decide
- **Multi-jurisdiction compliance notes**: in the MCP workflow, every final or escalated recommendation lists the rules a person should check: UK by default, or the EU or US list when `jurisdiction` is set in the workflow state. A prompt for human review, not an automated legal check
- **Observability**: every agent step in both workflows is sent to Langfuse as an event with its status (and timing when it succeeds)
- **Evaluation**: real DeepEval metrics (answer relevancy and faithfulness to the retrieved documents) judged by Google's Gemini on its free tier, plus keyword coverage. A judge error is reported, never replaced by a guessed score. Model calls go one at a time at the free tier's pace, and a rate-limit reply is waited out and retried. Run by hand from GitHub Actions (Evaluation workflow) or with `python3 src/evaluation/evaluator.py`
- **Engineering practice**: Dockerised, CI/CD pipeline, pinned dependencies, secrets kept out of the repo

## Domain

Built around M&A due diligence and AI governance, but deliberately domain-agnostic. Swap the documents and prompts and the same stack becomes a regulatory compliance platform or a procurement platform.

## Companion Projects

**Project Riverbank**: 19-agent M&A AI governance architecture built in Azure AI Foundry using Microsoft Agent Framework. Addresses EU AI Act Article 26 deployer obligations in M&A. SHA-256 hash-chained tamper-evident audit log. Three-layer governance gate (adversarial resilience, guardrail, traffic-light). Research: SSRN Abstract ID 7053519, selected for SSRN's Corporate Governance Network eJournal, edited at Harvard Law School.

**M&A Delivery Operating Model**: 9-agent delivery and risk governance system (Azure AI Foundry, May 2026). Three agent spines: risk intelligence, delivery, compliance.

Together: **32 unique agents across three builds, spanning Azure AI Foundry and open-source environments. API spend on this build: US$0.05.**

## Quick Start

Needs Python 3.11 or newer (CI and Docker use 3.12).

```bash
git clone https://github.com/furtadozohra-byte/enterprise-ai-platform
cd enterprise-ai-platform
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Add the key for your chosen model to .env (LLM_MODEL picks the provider)
export PYTHONPATH=$PWD
python3 src/rag/pipeline.py              # loads a sample document into the knowledge base
python3 src/workflows/ma_workflow_mcp.py # runs the MCP workflow
python3 -m pytest -q tests               # fresh-install tests: never read .env, never call a paid model
```

## Results

- RAG pipeline: semantic search operational, ChromaDB embedded
- MCP server: 3 read-only enterprise tools. Tests start the real server and talk to it over the MCP protocol: they list the tools and prove a failing tool is caught, not passed off as a result
- MCP workflow (LangGraph): 5 agents (retrieval, analysis, governance, human review, report) behind an input-safety gate, with conditional routing to human review. A second, simpler workflow (src/workflows/ma_workflow.py) runs without MCP or the gate
- Guardrails: input-safety gate in front of the agents in the MCP workflow; compliance note on every final or escalated recommendation in the MCP workflow
- Evaluation, 4 Dec 2026 (DeepEval, gemini-3.6-flash as both answer model and judge, 2 test questions): answer relevancy 1.00 and faithfulness 1.00 on both questions, 2/2 passed, 0 judge errors; keyword coverage 0.50 and 1.00 (Actions run 47317168821). The test set grows with the department agents
- CI/CD: tests on every push to main and every pull request into main, including fresh-install tests of the MCP server, evaluator, gateway and workflow routing; Docker image builds on main
- **Total build cost: US$0.05** (recorded API spend)

## Built By

Zohra Furtado | AI Strategy Lead & AI Solution Architect | Agentic AI & Multi-Agent Builder | AI Governance
- Master of Laws (LLM) (Commendation, Distinction in Commercial Law) | Oxford Saïd AI Programme (91.9%)
- 50+ jurisdiction M&A experience
- Research: SSRN Abstract ID 7053519, selected for SSRN's Corporate Governance Network eJournal, edited at Harvard Law School
- [LinkedIn](https://linkedin.com/in/zohrafurtado)
- [GitHub](https://github.com/furtadozohra-byte)
