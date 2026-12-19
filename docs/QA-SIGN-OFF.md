# QA Verification Sign-Off (Task #28)

Verified against the deterministic 50-triplet corpus (`seed = 2026`) implementing all 7 acceptance scenarios defined in [`docs/QA-PLAN.md`](./QA-PLAN.md).

## Acceptance Scenario Results

| # | Scenario | Status | Evidence |
|---|---|---|---|
| 1 | Clean match auto-approved with zero LLM calls and zero cost | PASS | All clean triplets stopped at Tier 0 (`tokens_used = 0`, `cost = $0.000000`) |
| 2 | Partial delivery overbill routes to Warehouse & Logistics with variance | PASS | Correct `line_item_diffs` and variance amount, SLA 24h |
| 3 | Price variance routes to Procurement with PO vs invoice evidence | PASS | Includes both `po_unit_price` and `unit_price`, SLA 48h |
| 4 | Missing GRN routes to Warehouse & Logistics | PASS | Preserves `grn_id = null`, SLA 24h |
| 5 | Duplicate invoice routes to Finance | PASS | Duplicate IDs blocked prior to payment, SLA 12h |
| 6 | Every ticket has evidence, confidence score, and audit entry | PASS | Append-only audit log entries + SHA-256 integrity hash on export |
| 7 | No raw IBAN, account number, tax ID, or phone reaches prompts or packets | PASS | Structured and regex redaction verified with 0 leaks |

## Benchmark Snapshot (Deterministic Local Run)

- Corpus size: `100` triplets (`seed = 2026`)
- Same dataset comparison (`naive_is_estimate: true`)
- Cost reduction (tiered vs estimated naive all-LLM): `59.35%` (`$0.347167` saved)
- Note: Real provider latency/cost benchmarks require live API keys and deployed endpoints.
