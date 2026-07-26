# Enterprise AI Platform

A production-grade, vendor-agnostic agentic AI platform demonstrating the full enterprise AI stack. Built to show end-to-end capability across orchestration, RAG, MCP, observability, evaluation, and CI/CD.

## Architecture
## Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Orchestration | LangGraph | Multi-agent workflow management |
| LLM Gateway | LiteLLM | Vendor-agnostic model routing |
| Vector DB | ChromaDB | Semantic document retrieval |
| RAG | LangChain | Document ingestion and retrieval |
| Tool Protocol | MCP (Anthropic) | Universal agent tool standard |
| Memory | Session State | Conversation context persistence |
| Guardrails | Custom + LLM | Input safety + jurisdiction compliance |
| Observability | Langfuse | Full trace visibility and cost tracking |
| Evaluation | DeepEval | Agent output quality scoring |
| Containerisation | Docker | Environment consistency |
| CI/CD | GitHub Actions | Automated testing and deployment |

## Key Features

- **Vendor agnostic**: Switch between Claude, GPT-4o, Gemini with one config change via LiteLLM
- **MCP integration**: Universal tool protocol connecting agents to external systems
- **Multi-jurisdiction guardrails**: UK, EU, US compliance rules applied automatically
- **Human-in-the-loop**: Automatic escalation gate for high-risk decisions
- **Full observability**: Every agent step traced in Langfuse dashboard
- **Evaluation framework**: Automated quality scoring on agent outputs (0.90 score achieved)
- **Production ready**: Dockerised, CI/CD pipeline, secrets management

## Domain

Built around M&A due diligence and AI governance - but the architecture is deliberately domain-agnostic. Swap the documents and prompts to deploy for any complex multi-stakeholder workflow.

## Companion Project

This platform complements [Project Riverbank](https://github.com/furtadozohra-byte) - a 19-agent M&A governance architecture built in Azure AI Foundry using Microsoft Agent Framework. Together they demonstrate full-stack AI architecture capability across both cloud-native and open-source stacks.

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
- MCP server: 3 enterprise tools registered and callable
- LangGraph workflow: 5 agents orchestrated with conditional routing
- Guardrails: input safety blocking operational, jurisdiction compliance active
- Evaluation: 0.90 relevancy score, 2/2 tests passed
- CI/CD: automated test pipeline on every push

## Built By

Zohra Furtado | AI Solution Architect | LangGraph • MCP • RAG • Multi-Agent Systems
- LLM in Law | Oxford Saïd AI Programme (91.9%)
- 50+ jurisdiction M&A experience
- [LinkedIn](https://linkedin.com/in/zohra-furtado)
