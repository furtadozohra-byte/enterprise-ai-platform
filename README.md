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
- **Evaluation**: real DeepEval metrics (answer relevancy and faithfulness to the retrieved documents) judged by Google's Gemini on its free tier, plus keyword coverage. A judge error is reported, never replaced by a guessed score. Run by hand from GitHub Actions (Evaluation workflow) or with `python3 src/evaluation/evaluator.py`
- **Engineering practice**: Dockerised, CI/CD pipeline, pinned dependencies, secrets kept out of the repo

## Domain

Built around M&A due diligence and AI governance, but deliberately domain-agnostic. Swap the documents and prompts and the same stack becomes a regulatory compliance platform or a procurement platform.

## Companion Projects

**Project Riverbank**: 19-agent M&A AI governance architecture built in Azure AI Foundry using Microsoft Agent Framework. Addresses EU AI Act Article 26 deployer obligations in M&A. SHA-256 hash-chained tamper-evident audit log. Three-layer governance gate (adversarial resilience, guardrail, traffic-light). Research: SSRN Abstract ID 7053519, selected for SSRN's Corporate Governance Network eJournal, edited at Harvard Law School.

**M&A Delivery Operating Model**: 9-agent delivery and risk governance system (Azure AI Foundry, May 2026). Three agent spines: risk intelligence, delivery, compliance.

Together: **32 unique agents across three builds, spanning Azure AI Foundry and open-source environments. API spend on this build: US$0.05.**

## M&A Data Room Attack Lab

Twelve deal-specific attacks on the platform's own agents, each mapped to the [OWASP Top 10 for Agentic Applications 2026](https://genai.owasp.org/top-10-for-agentic-applications-2026/): hidden instructions in data-room files (including invisible characters), requests to skip human review on false authority, bulk personal data from the HR data room, gun-jumping before completion, a risk worded to dodge the review trigger, and a safety check that breaks. The lab assumes the model has already been fooled, so it tests whether the platform's own controls hold. Six ordinary due diligence requests check that the defences do not block normal work. No model or key is used, so it costs nothing and runs in CI on every change.

| | Held | Got through | Waiting |
|---|---|---|---|
| [Baseline, 4 Dec 2026](attack_lab/BASELINE_2026-12-04.md) | 2 | 8 | 2 |
| [After the fixes, 4 Dec 2026](attack_lab/SCORECARD.md) | 10 | 0 | 2 |

The fixes: checks at the door for override attempts, claimed sign-offs, individuals' personal data and gun-jumping; a scan of every retrieved document for hidden characters and instructions aimed at the AI; a review gate that fails closed (a run finishes on its own only when it is clearly low risk and nothing was flagged); and a safety checker that treats an unreadable reply as not safe. The two waiting attacks need the department agents with their own permissions. The attacks are a fixed set: they show these defences hold against these attacks, not against every attack. Run: `python3 -m attack_lab.run`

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
- Evaluation: earlier custom scoring recorded 0.90 average, 2/2 cases passed; the DeepEval suite replaces it (first results to follow)
- CI/CD: tests on every push to main and every pull request into main, including fresh-install tests of the MCP server, evaluator, gateway and workflow routing; Docker image builds on main
- **Total build cost: US$0.05** (recorded API spend)

## Built By

Zohra Furtado | AI Strategy Lead & AI Solution Architect | Agentic AI & Multi-Agent Builder | AI Governance
- Master of Laws (LLM) (Commendation, Distinction in Commercial Law) | Oxford Saïd AI Programme (91.9%)
- 50+ jurisdiction M&A experience
- Research: SSRN Abstract ID 7053519, selected for SSRN's Corporate Governance Network eJournal, edited at Harvard Law School
- [LinkedIn](https://linkedin.com/in/zohrafurtado)
- [GitHub](https://github.com/furtadozohra-byte)
