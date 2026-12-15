# Backend API and Ledger

Tasks #2, #4, #8, #11, #15, #17 and #24 are implemented in `backend/`.
The API uses fake deterministic models by default. No API key or network provider is
required for tests or the local demo.

## Run locally

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
$env:DATABASE_URL = "sqlite:///./infriqa.db"  # default if omitted
uvicorn app.main:app --reload
```

Use a PostgreSQL URL in deployment, for example:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://USER:PASSWORD@localhost:5432/infriqa"
```

The application applies the checked-in Alembic migration on startup. It creates
`triplets`, `exception_tickets`, `telemetry_logs`, `audit_log` and `vendors`.
`audit_log` has database triggers that reject every `UPDATE` and `DELETE`.

## Generate the demo corpus

```powershell
cd backend
python -m app.data.generator --out data/synthetic_triplets.json --count 100 --seed 2026
```

The generator is deterministic. A 100-record corpus contains exactly 60 clean
triplets, 15 partial-delivery overbills, 10 price variances, 10 missing-GRN cases
and 5 invoices that duplicate earlier clean invoices.

## Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /health` | Database-aware health check. |
| `POST /ingest` | Accept canonical JSON or a `.json` / text-PDF multipart file. Redacts, matches, investigates exceptions and persists outcome, telemetry and audit entry. |
| `GET /exceptions?department=&status=` | List persisted exception tickets. |
| `GET /exceptions/{ticket_id}` | Retrieve a ticket. |
| `POST /exceptions/{ticket_id}/resolve` | Apply `APPROVE`, `RESOLVE`, `HOLD`, `ESCALATE` or `SEND_DISPUTE`, then append an immutable audit entry. |
| `GET /ops-metrics` | Return live latency, tokens, cost, naive-all-LLM estimate, savings, PII events and fallback metrics. |
| `POST /benchmark` | Compare estimated naive-all-LLM processing against actual tiered routing over the same corpus. |
| `POST /reconcile-split-shipment` | Aggregate multiple GRNs for a PO before deterministic matching. |
| `GET /vendor-patterns?vendor_name=` | Return persisted vendor exception patterns. |
| `GET /exceptions/{ticket_id}/audit-packet` | Download a JSON evidence packet with ticket, source triplet, telemetry, immutable audit history and SHA-256 integrity hash. |

### JSON ingest example

```powershell
$triplet = (Get-Content data/synthetic_triplets.json -Raw | ConvertFrom-Json | Select-Object -First 1) |
  ConvertTo-Json -Depth 10
Invoke-RestMethod http://127.0.0.1:8000/ingest `
  -Method Post `
  -ContentType "application/json" `
  -Body $triplet
```

`POST /ingest` accepts one `DocumentTriplet`, not an array. Use the generated file
as a source for individual records as shown above, or send a multipart `file` upload.
Malformed documents return `NEEDS_REVIEW`, persist diagnostics and never reach a
model.

### Resolve example

```json
{
  "action": "HOLD",
  "actor": "ap-analyst@example.test",
  "note": "Awaiting warehouse confirmation."
}
```

### Benchmark request

```json
{
  "corpus_size": 50,
  "seed": 2026
}
```

The response marks `naive_is_estimate: true`. It models the cost of sending every
record to the reasoning tier. It does not claim live-provider performance.
