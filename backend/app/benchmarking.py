"""In-process naive-all-LLM versus tiered-routing comparison for ``POST /benchmark``."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass

from app.contracts import DocumentTriplet
from app.data.generator import DEFAULT_SEED, generate_triplets
from app.pipeline import Outcome, Pipeline
from app.routing import ModelRouter, Tier


@dataclass
class BenchmarkMetrics:
    requests: int = 0
    auto_approved: int = 0
    exceptions: int = 0
    needs_review: int = 0
    latency_ms: int = 0
    tokens_used: int = 0
    estimated_cost_usd: float = 0.0
    fallback_count: int = 0

    def payload(self) -> dict:
        data = asdict(self)
        data["estimated_cost_usd"] = round(self.estimated_cost_usd, 6)
        data["average_latency_ms"] = round(self.latency_ms / self.requests, 2) if self.requests else 0.0
        return data


def _naive_baseline(result) -> tuple[float, int]:
    """Read the canonical per-ingest baseline that `/ops-metrics` persists."""
    cost = (
        result.ticket.telemetry.naive_all_llm_cost_usd
        if result.ticket is not None
        else sum(log.naive_all_llm_cost_usd for log in result.telemetry)
    )
    reasoning_price = result.ticket and None  # retain a simple false-y branch for type narrowing below
    del reasoning_price
    return cost, 0


def run_benchmark(
    router: ModelRouter,
    triplets: list[DocumentTriplet] | None = None,
    *,
    corpus_size: int = 100,
    seed: int = DEFAULT_SEED,
) -> dict:
    """Compare one persisted naive baseline and one tiered run for the same input IDs.

    A pipeline result already records the hypothetical all-reasoning baseline used by
    `/ops-metrics`. Reusing that value avoids reporting two incompatible definitions
    of cost savings. The baseline remains an estimate and never invokes providers.
    """
    corpus = triplets or generate_triplets(corpus_size, seed)
    if not corpus:
        raise ValueError("benchmark requires at least one triplet")

    naive = BenchmarkMetrics()
    tiered = BenchmarkMetrics()
    pipeline = Pipeline(router)
    seen_invoice_ids: set[str] = set()
    reasoning_price = router.prices[Tier.TIER_2]

    for triplet in corpus:
        started = time.perf_counter()
        result = pipeline.process(triplet, seen_invoice_ids=seen_invoice_ids, ticket_id=f"BENCH-{triplet.triplet_id}")
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        baseline_cost, _ = _naive_baseline(result)

        naive.requests += 1
        naive.estimated_cost_usd += baseline_cost
        if reasoning_price:
            naive.tokens_used += round(baseline_cost / reasoning_price * 1_000)

        tiered.requests += 1
        tiered.latency_ms += max(elapsed_ms, sum(log.latency_ms for log in result.telemetry))
        tiered.tokens_used += sum(log.tokens_used for log in result.telemetry)
        tiered.estimated_cost_usd += sum(log.estimated_cost_usd for log in result.telemetry)
        tiered.fallback_count += sum(1 for log in result.telemetry if log.fallback_triggered)
        if result.outcome is Outcome.AUTO_APPROVED:
            naive.auto_approved += 1
            tiered.auto_approved += 1
        elif result.outcome is Outcome.EXCEPTION:
            naive.exceptions += 1
            tiered.exceptions += 1
        else:
            naive.needs_review += 1
            tiered.needs_review += 1
        seen_invoice_ids.add(triplet.invoice.invoice_id)

    naive_payload, tiered_payload = naive.payload(), tiered.payload()
    savings = max(naive_payload["estimated_cost_usd"] - tiered_payload["estimated_cost_usd"], 0.0)
    return {
        "dataset_size": len(corpus),
        "triplet_ids": [triplet.triplet_id for triplet in corpus],
        "same_dataset": True,
        "naive_is_estimate": True,
        "naive_all_llm": naive_payload,
        "tiered_routing": tiered_payload,
        "cost_saved_usd": round(savings, 6),
        "cost_reduction_pct": round(savings / naive_payload["estimated_cost_usd"] * 100, 2)
        if naive_payload["estimated_cost_usd"]
        else 0.0,
    }
