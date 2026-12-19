# InfrIQa: Autonomous AP Exception Investigator

InfrIQa checks supplier invoices against their purchase order (PO) and goods receipt note (GRN). Clean matches are approved by plain Python rules at zero AI cost. Only mismatches go to a small team of AI agents, which explain the root cause with evidence, route the ticket to the right department, and draft the vendor email.

Built for the Infriqa hackathon. Final submission on Unstop: **20 Dec 2026, 11:59 PM IST**.

## Status

| Part | State | Owner |
|---|---|---|
| Shared data contracts | Done (#1) | Lidiya |
| Deterministic 3-way match gate | Done (#3) | Lidiya |
| PII and bank-detail redaction | Done (#6) | Lidiya |
| LangGraph agent swarm | Done (#7) | Lidiya |
| Tiered model routing, Docker, CI | Done (#10) | Lidiya |
| Fallback and retry engine | Done (#16) | Lidiya |
| Benchmark harness, security tests | Harness done, real run pending (#20, #21) | Anshuman |
| Synthetic data, database, FastAPI API | Done locally (#2, #4, #8, #11, #15, #17, #24) | Prateek |
| Next.js dashboard | In progress (#5, #9, #12) | Shrikant |
| Live deployment on infriqa.ai | Pending (#13) | Lidiya |

The plan, owners and due dates for every task are in [docs/PLAN-INDEX.md](docs/PLAN-INDEX.md).

## How it works

```mermaid
flowchart LR
  In[Invoice + PO + GRN] --> V[Validate]
  V -->|malformed| NR[Needs review]
  V --> R[Redact PII]
  R --> G[Deterministic match gate]
  G -->|clean| A[Auto-approve, 0 LLM calls]
  G -->|exception| I[Investigator agent]
  I --> O[Ownership router agent]
  O --> D[Drafter agent]
  D --> T[Exception ticket]
  T -->|confidence < 0.6| E[Escalated to a human]
```

1. **Validate.** Bad documents (missing fields, negative quantities, no lines) are returned as `NEEDS_REVIEW` with readable reasons. They never reach a model.
2. **Redact.** Bank account (IBAN), phone and tax id fields are masked before anything can reach an LLM. Free text is also scanned for IBANs, account numbers, phones, emails and GSTIN/PAN/EIN ids.
3. **Match gate.** Plain Python, no network. It checks, in order: duplicate invoice id, missing GRN, billing above what was ordered or received (zero tolerance), items not on the PO, and unit prices more than 2% off the PO (configurable).
4. **Agents (exceptions only).**
   - *Investigator* writes the root cause. The answer must cite the invoice id and the affected item codes, or it is rejected.
   - *Ownership router* assigns the department and SLA from a fixed policy table. The model only explains the choice.
   - *Drafter* writes the vendor email or internal brief. Its output is scanned for PII again.
5. **Self-healing.** Rate limits and timeouts are retried with backoff. If the reasoning model is down, the light model answers. If every model is down, the agents fall back to deterministic evidence-based text, cap confidence at 0.5 and escalate the ticket. Every fallback is logged.

### Routing policy

| Exception | Department | SLA |
|---|---|---|
| Partial delivery overbill | Warehouse & Logistics | 24h |
| Missing GRN | Warehouse & Logistics | 24h |
| Unit price variance | Procurement | 48h |
| Item not on PO | Procurement | 48h |
| Duplicate invoice | Finance | 12h |

### Model tiers

| Tier | Used for | Model |
|---|---|---|
| Tier 0 | Validation, redaction, match gate | Python rules, no cost |
| Tier 1 | Ownership explanation | Light model |
| Tier 2 | Root cause, email drafting | Reasoning model (falls back to light) |

The model code works with any provider. The interface is in `backend/app/agents/llm.py`. No real provider is connected yet: the demo and all tests use a deterministic fake model, so they need no API key.

## Repository layout

| Path | Contents |
|---|---|
| `backend/app/contracts.py` | Shared data models (source of truth) |
| `backend/app/matching/gate.py` | Deterministic 3-way match gate |
| `backend/app/guardrails/redaction.py` | PII and bank-detail redaction |
| `backend/app/agents/` | LangGraph swarm, LLM interface, fallback and retry |
| `backend/app/routing.py` | Model tiers and cost accounting |
| `backend/app/pipeline.py` | End-to-end pipeline used by the API |
| `benchmark/` | Naive all-LLM vs tiered benchmark harness |
| `docs/` | Plan, contracts, JSON schemas, QA plan |
| `frontend/` | Next.js dashboard (in progress) |
| `.github/workflows/ci.yml` | Lint, tests, schema check, Docker build |

## Setup

Requires Python 3.11 or newer.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q                             # run the tests
python -m app.cli demo                # run sample invoices through the pipeline
```

The demo prints one line per invoice, for example:

```text
INV-1001: AUTO_APPROVED (0 LLM calls)
INV-8841: PARTIAL_DELIVERY_OVERBILL -> Warehouse & Logistics (SLA 24h, confidence 0.96, ...)
  Invoice INV-8841 bills 100 units of MTR-X2 at $50.00, while PO-4410 allows 100 and GRN-9920 confirms 75 received. Net variance: $1,250.00.
```

Docker:

```powershell
docker build -t infriqa-backend backend
docker run --rm -p 8000:8000 infriqa-backend
# In another terminal: Invoke-RestMethod http://127.0.0.1:8000/health
```

## Using the pipeline

```python
from app.agents.llm import FakeLLM
from app.pipeline import Pipeline
from app.routing import ModelRouter

pipeline = Pipeline(ModelRouter(light=FakeLLM("light"), reasoning=FakeLLM("reasoning")))
result = pipeline.process_payload(raw_json, seen_invoice_ids={"INV-0001"})

result.outcome       # AUTO_APPROVED, EXCEPTION or NEEDS_REVIEW
result.ticket        # ExceptionTicket for exceptions, else None
result.telemetry     # per-stage latency, tokens, cost, fallback flags
result.diagnostics   # readable reasons for any fallback or rejection
```

The ticket format is described in [docs/contracts.md](docs/contracts.md), with JSON Schemas in [docs/schemas/](docs/schemas/). After changing `contracts.py`, regenerate the schemas with `python -m app.export_schemas` from `backend/`. CI fails if they are out of date.

## API

The FastAPI backend is available now. It persists the pipeline result, per-stage telemetry and immutable audit entries through Alembic-managed PostgreSQL-compatible tables. The API also supports the synthetic corpus, live `/ops-metrics`, a same-dataset `/benchmark` comparison, split-shipment reconciliation, vendor profiles and exportable audit packets.

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

See [docs/API.md](docs/API.md) for setup, database configuration, upload formats and request examples.

## Benchmarks

The harness in [benchmark/](benchmark/README.md) compares sending every invoice to the reasoning model against tiered routing.

```powershell
python -m benchmark --source mock --corpus-size 120 --out results
```

The files in `results/sample/` come from the **mock** adapter. They only prove the harness runs end to end and are not AI performance results. The backend now exposes `POST /benchmark`, which compares the same corpus through estimated naive all-LLM routing and the real local tiered pipeline. Real provider numbers still require a deployed app, configured provider models and non-placeholder prices in `backend/app/routing.py`.

## Testing

| Suite | Command | Covers |
|---|---|---|
| Backend | `cd backend; pytest -q` | Contracts, matching, redaction, agents, generator, migrations, immutable audit log, FastAPI, telemetry, benchmark and stretch endpoints |
| Security | `pytest tests -q` from the repo root (uses the backend venv) | Redaction and resilience rules against the benchmark corpus |

CI runs the backend suite, `ruff`, the schema check and a Docker build on every push and pull request.

## Team

| Person | Area |
|---|---|
| Lidiya ([@alwaysalearner1234](https://github.com/alwaysalearner1234)) | Lead architect, AI agents, deployment |
| Prateek ([@1prateekanand](https://github.com/1prateekanand)) | Backend API, database, synthetic data |
| Shrikant ([@shrikanthnahak1506-svg](https://github.com/shrikanthnahak1506-svg)) | Frontend |
| Anshuman ([@anshumanhq](https://github.com/anshumanhq)) | DevOps, monitoring, benchmarks |
