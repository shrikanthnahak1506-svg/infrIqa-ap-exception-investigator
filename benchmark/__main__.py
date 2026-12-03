"""CLI: python -m benchmark --source mock --corpus-size 120 --out results

Produces JSON / CSV / Markdown (+ optional PNG charts if matplotlib is present).
Every artifact carries the MOCK banner unless --source live-http was used.
"""
from __future__ import annotations
import argparse
import csv
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from .core import build_corpus, make_adapter, aggregate

MOCK_BANNER = "MOCK — NOT REAL AI PERFORMANCE (harness smoke run only)"


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _write_csv(path: Path, rows: list[dict]) -> None:
    fields = [
        "mode", "triplet_id", "scenario", "ok",
        "latency_ms", "input_tokens", "output_tokens", "cost_usd",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in fields})


def _write_md(path: Path, payload: dict, source: str, banner: str | None) -> None:
    agg = payload["aggregate"]["by_mode"]
    lines = [f"# InfrIQa Benchmark — {payload['run_id']}", ""]
    if banner:
        lines += [f"> **{banner}**", ""]
    lines += [
        f"- Source: `{source}`",
        f"- Corpus size: {payload['corpus_size']}",
        f"- Scenarios: {', '.join(payload['scenarios'])}",
        f"- Started: {payload['started_at']}",
        "",
        "## Summary",
        "",
        "| Metric | naive | tiered |",
        "|---|---|---|",
    ]
    keys = [
        "requests", "success", "failed",
        "avg_latency_ms", "median_latency_ms", "p95_latency_ms", "p99_latency_ms",
        "input_tokens_total", "output_tokens_total",
        "estimated_cost_usd_total", "cost_per_successful_exception_usd", "retries",
    ]
    for k in keys:
        lines.append(f"| {k} | {agg['naive'].get(k)} | {agg['tiered'].get(k)} |")
    lines += ["", "## Notes", ""]
    if banner:
        lines += [
            "- This is a **harness smoke run** against a deterministic mock adapter.",
            "- Real naive-vs-tiered numbers must be produced with `--source live-http` ",
            "  once `/benchmark` (Task #17) is live and Lidiya has confirmed the deployment.",
            "- Never publish a MOCK artifact as a benchmark result.",
        ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _try_charts(outdir: Path, payload: dict, banner: str | None) -> list[str]:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return []
    chart_dir = outdir / "charts"
    chart_dir.mkdir(parents=True, exist_ok=True)
    produced: list[str] = []

    agg = payload["aggregate"]["by_mode"]
    # p95 latency bar
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.bar(["naive", "tiered"],
           [agg["naive"]["p95_latency_ms"], agg["tiered"]["p95_latency_ms"]],
           color=["#c0504d", "#4f81bd"])
    ax.set_ylabel("p95 latency (ms)")
    title = "p95 latency — naive vs tiered"
    if banner:
        title += "  [MOCK]"
    ax.set_title(title)
    p = chart_dir / "latency_p95.png"
    fig.tight_layout(); fig.savefig(p, dpi=140); plt.close(fig)
    produced.append(str(p))

    # cost per successful exception bar
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.bar(["naive", "tiered"],
           [agg["naive"]["cost_per_successful_exception_usd"],
            agg["tiered"]["cost_per_successful_exception_usd"]],
           color=["#c0504d", "#4f81bd"])
    ax.set_ylabel("USD per successful exception")
    title = "cost per successful exception — naive vs tiered"
    if banner:
        title += "  [MOCK]"
    ax.set_title(title)
    p = chart_dir / "cost_per_exception.png"
    fig.tight_layout(); fig.savefig(p, dpi=140); plt.close(fig)
    produced.append(str(p))
    return produced


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", choices=("mock", "live-http"), default="mock")
    ap.add_argument("--url", default=None, help="required for live-http")
    ap.add_argument("--corpus-size", type=int, default=120,
                    help=">=100 to match Task #20 requirement")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--out", default="results")
    args = ap.parse_args()

    if args.source == "live-http" and not args.url:
        raise SystemExit("--source live-http requires --url")

    run_id = _now()
    outdir = Path(args.out) / run_id
    outdir.mkdir(parents=True, exist_ok=True)

    banner = MOCK_BANNER if args.source == "mock" else None
    corpus = build_corpus(args.corpus_size, seed=args.seed)
    started = datetime.now(timezone.utc).isoformat()

    rows: list[dict] = []
    for triplet in corpus:
        for mode in ("naive", "tiered"):
            adapter = make_adapter(mode, args.source)
            t0 = time.perf_counter()
            try:
                ticket = adapter.investigate(triplet)
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                tel = ticket.get("telemetry", {})
                rows.append({
                    "mode": mode,
                    "triplet_id": triplet["triplet_id"],
                    "scenario": triplet["scenario"],
                    "ok": True,
                    "latency_ms": float(tel.get("latency_ms", elapsed_ms)),
                    "input_tokens": int(tel.get("input_tokens", 0)),
                    "output_tokens": int(tel.get("output_tokens", 0)),
                    "cost_usd": float(tel.get("estimated_cost_usd", 0.0)),
                })
            except Exception as e:
                rows.append({
                    "mode": mode,
                    "triplet_id": triplet["triplet_id"],
                    "scenario": triplet["scenario"],
                    "ok": False,
                    "latency_ms": (time.perf_counter() - t0) * 1000.0,
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "cost_usd": 0.0,
                    "error": type(e).__name__,
                })
            finally:
                adapter.close()

    payload = {
        "run_id": run_id,
        "banner": banner,
        "source": args.source,
        "corpus_size": len(corpus),
        "scenarios": sorted({t["scenario"] for t in corpus}),
        "started_at": started,
        "aggregate": aggregate(rows),
        "rows": rows,
    }

    _write_json(outdir / "benchmark.json", payload)
    _write_csv(outdir / "benchmark.csv", rows)
    _write_md(outdir / "benchmark.md", payload, args.source, banner)
    charts = _try_charts(outdir, payload, banner)

    print(f"[benchmark] run_id={run_id}")
    print(f"[benchmark] wrote -> {outdir}")
    print(f"[benchmark] charts: {len(charts)} produced"
          if charts else "[benchmark] charts: skipped (matplotlib not installed)")
    if banner:
        print(f"[benchmark] {banner}")


if __name__ == "__main__":
    main()