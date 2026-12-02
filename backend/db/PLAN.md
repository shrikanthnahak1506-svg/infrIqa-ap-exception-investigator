# Database Plan (Owner: Prateek)

## Tables
- `triplets`: invoice, PO and GRN documents (JSONB) with `scenario`.
- `exception_tickets`: matches `ExceptionTicket` in [docs/contracts.md](../../docs/contracts.md).
- `telemetry_logs`: matches `TelemetryLog`.
- `audit_log`: immutable, insert-only, one row per state change (actor, action, before/after, timestamp).
- `vendors`: mock vendor registry for the sandbox ledger.

## Rules
- Migrations with Alembic.
- Audit log rejects UPDATE and DELETE (trigger or revoked privileges).
- Indexes on `ticket_id`, `status`, `assigned_department`, `invoice_id` (duplicate detection).
- No secrets in the repo. Connection strings come from environment variables.

## Tasks
| # | Task | Due |
|---|---|---|
| 4 | Schema, migrations, immutable audit log | Dec 3 |
| 15 | Telemetry tables used by /ops-metrics | Dec 8 |

## Tests
Migration up/down test. Audit log update/delete rejection test. Seed idempotency test.
