# Benchmark harness (Task #20 — Anshuman)

Compares **Naive All-LLM** vs **Tiered** routing over the shared `DocumentTriplet` corpus, per `docs/contracts.md`.

## Run it now (MOCK)

```powershell
python -m benchmark --source mock --corpus-size 120 --out results
```

Outputs land in `results/<run_id>/`:

- `benchmark.json` — full payload + per-run rows
- `benchmark.csv` — flat rows, spreadsheet-friendly
- `benchmark.md` — summary table
- `charts/latency_p95.png`, `charts/cost_per_exception.png` (if matplotlib installed)

**Every artifact carries `MOCK — NOT REAL AI PERFORMANCE` and MUST NOT be reported as a benchmark result.**

MOCK runs exist to prove the harness works end-to-end while `/benchmark` (Task #17, Prateek + Lidiya) is still being built.

## Run it for real (once M1 + #17 land)

```powershell
$env:INFR_IQA_BASE_URL = "https://infriqa.ai"
python -m benchmark --source live-http --url $env:INFR_IQA_BASE_URL --corpus-size 100 --out results
```

The live adapter is stubbed until #17 ships. Once it does, results are produced **only** from that path, and only then may the delta between `naive` and `tiered` be cited as a measured saving.
