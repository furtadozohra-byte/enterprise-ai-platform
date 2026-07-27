# Enterprise AI Platform

A production-grade, vendor-agnostic agentic AI platform demonstrating the full enterprise AI stack. Built to show end-to-end capability across orchestration, RAG, MCP, observability, evaluation, and CI/CD.

> **[View full architecture diagram](docs/architecture.html)**

## Architecture
Companion architecture: **Project Riverbank** (19-agent M&A governance, Azure AI Foundry) + **Delivery Operating Model** (9-agent M&A delivery, Azure AI Foundry). Total across three builds: **32 unique agents**.

## Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Orchestration | LangGraph | Multi-agent workflow management |
| LLM Gateway | LiteLLM | Vendor-agnostic model routing |
| Vector DB | ChromaDB | Semantic document retrieval |
| RAG | LangChain | Document ingestion and retrieval |
| Tool Protocol | MCP (Anthropic MCP SDK v1.28) | Universal agent tool standard |
| Memory | Session State | Conversation context persistence |
| Guardrails | Custom + LLM | Input safety + jurisdiction compliance |
| Observability | Langfuse | Full trace visibility and cost tracking |
| Evaluation | DeepEval | Agent output quality scoring |
| Containerisation | Docker | Environment consistency |
| CI/CD | GitHub Actions | Automated testing and deployment |

## Key Features

- **Vendor agnostic**: Switch between Claude, GPT-4o, Gemini with one config change via LiteLLM
- **MCP integration**: Live MCP server with 3 registered enterprise tools called by LangGraph agents via MCP protocol
- **Multi-jurisdiction guardrails**: UK, EU, US compliance rules applied automatically on every output
- **Human-in-the-loop**: Automatic escalation gate for high-risk decisions
- **Full observability**: Every agent step traced in Langfuse dashboard
- **Evaluation framework**: Automated quality scoring on agent outputs (0.90 score achieved)
- **Production ready**: Dockerised, CI/CD pipeline, secrets management

## Domain

Built around M&A due diligence and AI governance — but deliberately domain-agnostic. Swap the documents and prompts and the same stack becomes a regulatory compliance platform, a procurement platform, or an HR transformation platform.

## Companion Projects

**Project Riverbank** — 19-agent M&A AI governance architecture built in Azure AI Foundry using Microsoft Agent Framework. Addresses EU AI Act Article 26 deployer obligations in M&A. SHA-256 hash-chained tamper-evident audit log. Three-layer governance gate (adversarial resilience, guardrail, traffic-light). Published research: SSRN Abstract ID 7053519, Harvard Law eJournal distribution.

**M&A Delivery Operating Model** — 9-agent delivery and risk governance system (Azure AI Foundry, May 2026). Three agent spines: risk intelligence, delivery, compliance.

Together: **32 unique agents across three builds, two cloud environments, US$0.05 total API spend on this build.**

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
- MCP server: 3 enterprise tools registered, live tool calls traced via Langfuse
- LangGraph workflow: 5 agents orchestrated with conditional routing and HITL gate
- Guardrails: input safety blocking operational, jurisdiction compliance active
- Evaluation: 0.90 relevancy score, 2/2 tests passed
- CI/CD: automated test pipeline on every push, Docker build green
- **Total build cost: US$0.05**

## Built By

Zohra Furtado | Multi-Agent AI Architect | AI Governance | Research to Production
- LLM (Commendation, Distinction in Commercial Law) | Oxford Said AI Programme (91.9%)
- 50+ jurisdiction M&A experience
- Published researcher: SSRN Abstract ID 7053519, Harvard Law eJournal distribution
- [LinkedIn](https://linkedin.com/in/zohrafurtado)
- [GitHub](https://github.com/furtadozohra-byte)
