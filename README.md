# P13 · AI-Powered E-Commerce Refund Solution with Governed AI Agents

Customer return → modal guardrails (off/monitor/redact/block) → LLM intake → commerce facts (also
exposed as a custom **MCP server**, optionally behind the ContextForge MCP gateway) → **ML** abuse-risk
model (scikit-learn) → **vision** check that the photo matches the ordered product → **asymmetric
policy** (the system may approve or ask for info, never reject on its own) → refund / info request /
reviewer queue → email (MailHog) → Streamlit **reviewer dashboard**. Redis holds cases and rate
limits, MinIO stores photos, all LLM traffic goes through the **Bifrost** gateway, prompts are
versioned in **Langfuse**, and every decision is in the hash-chained audit log.

```bash
cp .env.example .env
docker compose -f projects/p13-ecommerce-refund-agents/docker-compose.yml up --build      # repo root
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
