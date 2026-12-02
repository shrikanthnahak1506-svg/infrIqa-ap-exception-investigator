# QA Plan

## Principles
- Deterministic tests only. LLM calls use a fake deterministic LLM, so CI needs no API key or network.
- Every task ships with tests where applicable and a working demo.

## Test layers
| Layer | Scope | Owner |
|---|---|---|
| Unit | Match gate, redaction, schema validation, routing | Lidiya |
| Data | Generator distribution, fixed seed, schema validity | Prateek |
| DB | Migrations up/down, audit log rejects updates | Prateek |
| API | `/ingest`, `/exceptions`, `/resolve`, `/ops-metrics`, `/benchmark` against a test DB | Prateek |
| Component | Dashboard, diff viewer, action console, ops tab | Shrikant |
| E2E smoke | Playwright: preset click, exception view, resolve | Shrikant |
| Failure injection | Malformed docs, low confidence, rate limits trigger fallback | Lidiya, Anshuman |
| Security | PII and bank redaction logs, no secrets in repo | Anshuman |
| Benchmark | Naive all-LLM vs tiered over 100+ invoices | Anshuman |

## Acceptance scenarios (all 50+ triplets)
1. Clean match is auto-approved with zero LLM calls and zero cost.
2. Partial delivery overbill routes to Warehouse & Logistics with the correct variance.
3. Price variance routes to Procurement with PO vs invoice evidence.
4. Missing GRN routes to Warehouse & Logistics.
5. Duplicate invoice routes to Finance.
6. Every ticket has evidence-cited line diffs, a confidence score, and an audit entry.
7. No raw IBAN, account number, tax ID, or phone reaches the LLM prompt.

## Gates
- CI (lint and tests) green before merge.
- Code freeze 18 Dec. Final QA on the live infriqa.ai URL on 19 Dec.
