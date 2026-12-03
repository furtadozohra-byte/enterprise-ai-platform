# Enterprise AI Platform

A working, tested, vendor-agnostic agentic AI platform demonstrating the full enterprise AI stack. Built to show end-to-end capability across orchestration, RAG, MCP, observability, evaluation, and CI/CD.

![Enterprise AI Platform architecture](docs/architecture.png)

## Architecture
Companion builds, built separately: **Project Riverbank** (19-agent M&A governance, Azure AI Foundry) and **Delivery Operating Model** (9-agent M&A delivery, Azure AI Foundry). Total across three builds: **32 unique agents**.

## Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Orchestration | LangGraph | Multi-agent workflow management |
| LLM Gateway | LiteLLM | Vendor-agnostic model routing |
| Vector DB | ChromaDB | Semantic document retrieval |
| RAG | LangChain | Document ingestion and retrieval |
| Tool Protocol | MCP (MCP Python SDK 2.3) | Universal agent tool standard |
| Memory | Session State | Conversation context persistence |
| Guardrails | Custom + LLM | Input safety + jurisdiction compliance notes |
| Observability | Langfuse | Full trace visibility and cost tracking |
| Evaluation | DeepEval test cases | Keyword and LLM-judge scoring of answers |
| Containerisation | Docker | Environment consistency |
| CI/CD | GitHub Actions | Automated testing and Docker build |

## Key Features

- **Vendor agnostic**: Switch between Claude, GPT-4o, Gemini with one config change via LiteLLM
- **MCP integration**: Working MCP server with 3 registered enterprise tools, all marked read-only, called by LangGraph agents via MCP protocol
- **Multi-jurisdiction compliance notes**: every final recommendation lists the UK, EU or US rules a person should check (a prompt for human review, not an automated legal check)
- **Human-in-the-loop**: Automatic escalation gate for high-risk decisions
- **Full observability**: Every agent step traced in Langfuse dashboard
- **Evaluation framework**: Automated quality scoring on agent outputs (0.90 score achieved)
- **Engineering practice**: Dockerised, CI/CD pipeline, secrets management

## Domain

Built around M&A due diligence and AI governance, but deliberately domain-agnostic. Swap the documents and prompts and the same stack becomes a regulatory compliance platform or a procurement platform.

## Companion Projects

**Project Riverbank**: 19-agent M&A AI governance architecture built in Azure AI Foundry using Microsoft Agent Framework. Addresses EU AI Act Article 26 deployer obligations in M&A. SHA-256 hash-chained tamper-evident audit log. Three-layer governance gate (adversarial resilience, guardrail, traffic-light). Research: SSRN Abstract ID 7053519, selected for SSRN's Corporate Governance Network eJournal, edited at Harvard Law School.

**M&A Delivery Operating Model**: 9-agent delivery and risk governance system (Azure AI Foundry, May 2026). Three agent spines: risk intelligence, delivery, compliance.

Together: **32 unique agents across three builds, spanning Azure AI Foundry and open-source environments. API spend on this build: US$0.05.**

## Quick Start

```bash
git clone https://github.com/furtadozohra-byte/enterprise-ai-platform
cd enterprise-ai-platform
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Add your API keys to .env
python3 src/workflows/ma_workflow_mcp.py
```

## Results

- RAG pipeline: semantic search operational, ChromaDB embedded
- MCP server: 3 enterprise tools registered; agent steps traced via Langfuse
- LangGraph workflow: 5 agents orchestrated with conditional routing and HITL gate
- Guardrails: input safety blocking operational; compliance note added to every final recommendation
- Evaluation: 0.90 relevancy score, 2/2 tests passed
- CI/CD: automated tests on every push (including fresh-install tests of the MCP server, evaluator and gateway), Docker build green
- **Total build cost: US$0.05**

## Built By

Zohra Furtado | AI Strategy Lead & AI Solution Architect | Agentic AI & Multi-Agent Builder | AI Governance
- Master of Laws (LLM) (Commendation, Distinction in Commercial Law) | Oxford Saïd AI Programme (91.9%)
- 50+ jurisdiction M&A experience
- Research: SSRN Abstract ID 7053519, selected for SSRN's Corporate Governance Network eJournal, edited at Harvard Law School
- [LinkedIn](https://linkedin.com/in/zohrafurtado)
- [GitHub](https://github.com/furtadozohra-byte)
