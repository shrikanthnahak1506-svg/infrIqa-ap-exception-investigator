# Backend Plan (Owner: Prateek)

## Scope
FastAPI REST endpoints, PDF/JSON parser, synthetic data generator, telemetry and benchmark endpoints. Database details are in [db/PLAN.md](db/PLAN.md).

## Endpoints
- `POST /ingest`: parse a triplet, redact, run match gate, run swarm on exceptions, persist ticket.
- `GET /exceptions` (filter by department, status) and `GET /exceptions/{id}`.
- `POST /exceptions/{id}/resolve`: Approve, Hold, Escalate, Send dispute. Writes an audit entry.
- `GET /ops-metrics`: per-stage latency, tokens, cost, naive-all-LLM cost, PII events.
- `POST /benchmark`: run naive all-LLM vs tiered routing over the same dataset.
- `GET /health`.

## Tasks
| # | Task | Due |
|---|---|---|
| 2 | Synthetic data generator | Dec 2 |
| 8 | FastAPI endpoints and parser | Dec 4 |
| 11 | Integration into /ingest (with Lidiya) | Dec 6 |
| 15 | Telemetry and /ops-metrics | Dec 8 |
| 17 | /benchmark mode (with Lidiya) | Dec 9 |
| 24 | Stretch goals (only if stable) | Dec 15 |
| 26 | README API and data sections (with Lidiya) | Dec 18 |

## Tests
API integration tests against a test database. End-to-end test over all 50+ triplets.

## Note
Prateek is not on the GitHub repo, so his issues are created unassigned and name him as owner in the body.
