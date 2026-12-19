# InfrIQa: Autonomous AP Exception Investigator

Automated Accounts Payable 3-way matching (Invoice vs PO vs GRN). Clean matches are approved deterministically at zero LLM cost. Exceptions pass through PII redaction and tiered agent routing to produce evidence-cited root causes, department assignments, drafted communications, and immutable audit packets.

**Demo Video:** https://youtu.be/I-rR_7K5B1I

## How It Works

```mermaid
flowchart LR
  In[Invoice + PO + GRN] --> V[Validate Schema]
  V -->|malformed| NR[NEEDS_REVIEW]
  V -->|valid| R[Redact PII & Bank Details]
  R --> G[Tier 0 Match Gate]
  G -->|clean| A[AUTO_APPROVED — $0 LLM]
  G -->|exception| I[Investigator Agent — Tier 2]
  I --> O[Ownership Router — Tier 1]
  O --> D[Drafter Agent — Tier 2]
  D --> L[Immutable Audit Ledger]
  L -->|confidence < 0.6| E[ESCALATED to Human]
```

1. **Validate:** Malformed documents return `NEEDS_REVIEW` with readable reasons before touching any model.
2. **Redact:** Masks `vendor_bank_iban`, `contact_phone`, `tax_id`, plus free-text IBAN, GSTIN, PAN, EIN, email, phone, and account numbers prior to inference and export.
3. **3-Way Match Gate (Tier 0):** Checks duplicate invoice ID, missing GRN, quantity overbill (zero tolerance), unordered items, and unit price variance (>2% default).
4. **Agent Swarm (Exceptions Only):** Generates evidence-cited root cause, routes to owning department by policy, and drafts vendor/internal correspondence.
5. **Fallback & Escalation:** On model failure, falls back to deterministic evidence text, caps confidence at `0.5`, escalates the ticket, and logs the event.

### Routing Policy

| Exception | Department | SLA |
|---|---|---|
| Partial delivery overbill | Warehouse & Logistics | 24h |
| Missing GRN | Warehouse & Logistics | 24h |
| Unit price variance | Procurement | 48h |
| Unordered item | Procurement | 48h |
| Duplicate invoice | Finance | 12h |

## Features

- **Exception Queue:** KPI summary, Finance / Procurement / Warehouse & Logistics tabs, search, status filters, and one-click scenario presets.
- **3-Way Diff & Action Console:** Side-by-side Invoice / PO / GRN diff table with highlighted variances, root-cause evidence, drafted message preview, and `Approve` / `Hold` / `Send dispute` / `Escalate` / `Resolve` actions appended to the audit log.
- **Ingest & Split Shipments:** Scenario presets (with LLM outage/fallback toggle), custom JSON ingest, and multi-GRN split-shipment reconciliation.
- **Ops, Benchmarks & Audit:** Live charts for cost savings (naive all-LLM vs tiered), p95/avg latency per stage, routing distribution, repeatable seeded benchmark runner (`POST /benchmark`), vendor patterns, and immutable audit log.
- **Security, QA & Audit Packets:** Live PII redaction tester, runnable 7-scenario QA acceptance suite, architecture diagrams, and downloadable SHA-256 audit packets.

## Run the Web Dashboard

Requires Node.js 20+.

```bash
npm install
npm run dev      # http://localhost:3000
npm run lint     # tsc --noEmit
npm run build    # production build
```

## Run the Python Backend

Requires Python 3.11+.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate     # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -q
uvicorn app.main:app --reload
```

Docker:

```bash
docker build -t infriqa-backend backend
docker run --rm -p 8000:8000 infriqa-backend
```

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Service health check |
| `POST` | `/ingest` | Validate, redact, match, and persist a DocumentTriplet |
| `GET` | `/exceptions` | List tickets (`?department=&status=`) |
| `GET` | `/exceptions/:ticket_id` | Get ticket details |
| `POST` | `/exceptions/:ticket_id/resolve` | Apply resolution action with immutable audit entry |
| `GET` | `/exceptions/:ticket_id/audit-packet` | Export redacted JSON evidence packet with SHA-256 hash |
| `GET` | `/ops-metrics` | Live latency, tokens, cost, savings, PII, and fallback metrics |
| `POST` | `/benchmark` | Seeded naive all-LLM (estimate) vs tiered routing comparison |
| `POST` | `/reconcile-split-shipment` | Aggregate multiple GRNs before deterministic matching |
| `GET` | `/vendor-patterns` | Exception counts and variances grouped by vendor |

## QA & Benchmark Snapshot

- **Acceptance QA (`docs/QA-PLAN.md`):** 7/7 checks passing on 50 deterministic triplets (`seed = 2026`). See [docs/QA-SIGN-OFF.md](docs/QA-SIGN-OFF.md).
- **Local Deterministic Benchmark (`seed = 2026`, `n = 100`):** `59.35%` cost reduction vs estimated naive all-LLM (`naive_is_estimate: true`). Live provider numbers require configured API keys and deployed endpoints.

## Repository Layout

| Path | Contents |
|---|---|
| `src/`, `server/`, `server.ts` | React + Vite + Express dashboard workbench |
| `backend/` | FastAPI backend, Alembic migrations, match gate, redaction, swarm, pytest suite |
| `benchmark/` | Standalone naive vs tiered benchmark harness |
| `docs/` | Contracts, JSON schemas, API docs, architecture diagrams, QA plan & sign-off |
| `results/sample/` | Sample mock benchmark output |
| `tests/` | Redaction and resilience tests |
| `.github/workflows/ci.yml` | CI lint, tests, schema check, and Docker build |

## Team

| Member | Area |
|---|---|
| Lidiya ([@alwaysalearner1234](https://github.com/alwaysalearner1234)) | Lead architect, AI agents, deployment |
| Prateek ([@1prateekanand](https://github.com/1prateekanand)) | Backend API, database, synthetic data |
| Shrikant ([@shrikanthnahak1506-svg](https://github.com/shrikanthnahak1506-svg)) | Frontend |
| Anshuman ([@anshumanhq](https://github.com/anshumanhq)) | DevOps, monitoring, benchmarks |
