# P13 · AI-Powered E-Commerce Refund Solution with Governed AI Agents

> A governed AI refund system for e-commerce: agents approve genuine returns automatically, while an ML risk model, a vision check and an asymmetric policy keep abuse in check.

![Python](https://img.shields.io/badge/python-3.11-blue)
![Tests](https://img.shields.io/badge/tests-offline%20%E2%9C%93-brightgreen)
![Status](https://img.shields.io/badge/status-portfolio%20project-informational)

## Overview

Refund abuse is costly, but rejecting genuine customers is worse. Each return passes configurable guardrails (off, monitor, redact or block), an LLM intake step and commerce facts that are also exposed as a custom MCP server. A scikit-learn model scores abuse risk, and a vision check confirms the photo matches the ordered product. The policy is asymmetric: the system may approve or ask for more information, but never rejects on its own; rejections need a human reviewer, who uses a Streamlit dashboard. Redis holds cases and rate limits, MinIO stores photos, LLM traffic goes through the Bifrost gateway, prompts are versioned in Langfuse and every decision is audited.

## Architecture

```mermaid
flowchart LR
    CU["Customer return"] --> GM["Guardrail modes<br/>off / monitor / redact / block"] --> IN["LLM intake"] --> CF["Commerce facts<br/>MCP server"]
    CF --> ML["ML abuse-risk model"] --> VI["Vision check<br/>photo vs order"] --> PO{"Asymmetric policy"}
    PO -- approve --> RF["Refund"]
    PO -- need info --> INFO["Info request"]
    PO -- doubt --> RQ["Reviewer queue"] --> DASH["Streamlit dashboard"]
    RF & INFO --> MAIL["Email"]
    PO -.-> AUD["Hash-chained audit"]
```

## Highlights

- Asymmetric decision policy: automation can approve or ask, only humans can reject
- scikit-learn abuse-risk model plus a vision check of the return photo
- Commerce data exposed as a custom MCP server (optionally behind an MCP gateway)
- Modal guardrails, Bifrost LLM gateway, Langfuse prompt versioning and a hash-chained audit log
- Full local stack with Docker Compose: API, reviewer dashboard, MCP server, Redis, MinIO and MailHog

## Tech stack

| Area | Tools |
|---|---|
| Agents | LangGraph, OpenAI via Bifrost |
| ML | scikit-learn, joblib |
| Tools | MCP (FastMCP) |
| Data | Redis, MinIO |
| Prompt ops | Langfuse |
| UI / Serving | FastAPI, Streamlit, Docker Compose |

## Repository layout

| Path | Purpose |
|---|---|
| `app/agent.py` | Refund agent graph |
| `app/policy.py` | Asymmetric decision policy |
| `app/risk.py` | Abuse-risk scoring |
| `app/guardrail_modes.py` | Configurable guardrail modes |
| `app/mcp_server.py`, `app/services.py` | Commerce facts and MCP server |
| `app/api.py`, `app/store.py` | Returns API and case store |
| `dashboard/reviewer.py` | Streamlit reviewer dashboard |
| `ml/train_abuse_model.py` | Model training |
| `libs/aicommon/` | Shared library (see below) |
| `tests/` | Offline tests |

## Quick start

Requires Python 3.11+. Copy `.env.example` to `.env` and fill in the provider keys you use.

```bash
cp .env.example .env
docker compose up --build
# genuine customer: small, low-risk -> refunded automatically
curl -X POST localhost:8080/returns -F order_id=ORD-4 -F message="Size L is too big"
# serial returner: asked for info; appeal -> reviewer with a 'reject' recommendation
curl -X POST localhost:8080/returns -F order_id=ORD-2 -F message="Didn't like it"
curl -X POST localhost:8080/returns/RET-XXXX/appeal -F message="I return a lot because sizes vary"
# mismatched photo
curl -X POST localhost:8080/returns -F order_id=ORD-1 -F message="Shoes arrived damaged" -F photo=@sandal.jpg
open http://localhost:8501   # reviewer dashboard; http://localhost:8025 for emails
python ml/train_abuse_model.py && PYTHONPATH=. pytest -q tests
```

Ideas to take it further: similar-past-case search in Qdrant for reviewers, reviewer-agreement
tracking to tune thresholds, and a feedback loop that retrains the ML model on reviewer decisions.

## Tests

The test suite runs fully offline with fake LLMs and in-memory stores, so no API keys or cloud resources are needed.

```bash
make install && make test
```

## Shared library

`libs/aicommon/` is a small shared package used across the series: typed settings, an LLM factory (`LLM_PROVIDER` = `openai`, `vertex`, `databricks` or `litellm`), guardrails, a hash-chained audit log, chunking helpers and Qdrant utilities.

## About

Part of a 13-project series of end-to-end GenAI systems built by [@rsreddy-chereddy](https://github.com/rsreddy-chereddy), following Krish Naik Academy course outlines. All sample data is synthetic.
