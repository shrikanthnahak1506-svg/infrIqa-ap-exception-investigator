# InfrIQa Architecture Diagrams (Task #25)

## Multi-Agent Workflow Diagram

```mermaid
flowchart LR
  A[Invoice + PO + GRN] --> B[Validate Schema]
  B -->|invalid| R[NEEDS_REVIEW — Zero LLM Calls]
  B -->|valid| C[Tier 0 PII Redaction Guard]
  C --> D[Tier 0 Deterministic 3-Way Match Gate]
  D -->|clean| E[AUTO_APPROVED — $0 LLM Cost]
  D -->|exception| F[Investigator Agent — Tier 2]
  F --> G[Ownership Router — Tier 1]
  G --> H[Drafter Agent — Tier 2]
  H --> I[Immutable Audit Ledger]
  I -->|confidence < 0.6| J[ESCALATED to Human]
  I -->|confidence >= 0.6| K[Department Queue: Finance / Procurement / Warehouse]
```

## Cloud & Runtime Topology

```mermaid
flowchart TB
  User[AP Analyst Browser] --> Web[React + Vite Dashboard]
  Web -->|REST JSON| API[API Server — FastAPI / Express]
  API --> Redact[PII & Bank Redaction Guardrail]
  Redact --> Gate[Deterministic 3-Way Match Gate]
  Gate --> Swarm[Tiered Agent Swarm + Retry/Fallback]
  API --> DB[(Append-Only Audit Ledger & Tickets)]
  API --> Bench[Naive All-LLM vs Tiered Benchmark Runner]
  API --> Packet[SHA-256 Audit Packet Export]
  Mon[Health Checks & Diagnostics] --> API
```

## Routing Policy & SLA

| Exception Type | Assigned Department | SLA | Default Path |
|---|---|---|---|
| `PARTIAL_DELIVERY_OVERBILL` | Warehouse & Logistics | 24h | Tier 2 Multi-Agent |
| `MISSING_GRN` | Warehouse & Logistics | 24h | Tier 2 Multi-Agent |
| `PRICE_VARIANCE` | Procurement | 48h | Tier 2 Multi-Agent |
| `UNORDERED_ITEM` | Procurement | 48h | Tier 2 Multi-Agent |
| `DUPLICATE_INVOICE` | Finance | 12h | Tier 2 Multi-Agent |
