# InfrIQa Benchmark — 20261203T025150Z

> **MOCK — NOT REAL AI PERFORMANCE (harness smoke run only)**

- Source: `mock`
- Corpus size: 120
- Scenarios: CLEAN, DUPLICATE_INVOICE, MISSING_GRN, PARTIAL_DELIVERY_OVERBILL, PRICE_VARIANCE
- Started: 2026-12-03T02:51:50.207568+00:00

## Summary

| Metric | naive | tiered |
|---|---|---|
| requests | 120 | 120 |
| success | 120 | 120 |
| failed | 0 | 0 |
| avg_latency_ms | 2184.2 | 579.7 |
| median_latency_ms | 2184.2 | 724.0 |
| p95_latency_ms | 2184.2 | 724.0 |
| p99_latency_ms | 2184.2 | 724.0 |
| input_tokens_total | 81600 | 21120 |
| output_tokens_total | 45600 | 13440 |
| estimated_cost_usd_total | 0.7644 | 0.21504 |
| cost_per_successful_exception_usd | 0.00637 | 0.001792 |
| retries | 0 | 0 |

## Notes

- This is a **harness smoke run** against a deterministic mock adapter.
- Real naive-vs-tiered numbers must be produced with `--source live-http` 
  once `/benchmark` (Task #17) is live and Lidiya has confirmed the deployment.
- Never publish a MOCK artifact as a benchmark result.
