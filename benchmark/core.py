"""Contract-conformant core for the InfrIQa benchmark harness.

Everything here is derived from docs/contracts.md and QA-PLAN.md.
Default mode is MOCK — outputs must never be reported as real AI performance.
"""
from __future__ import annotations
import random
import statistics
from dataclasses import dataclass
from typing import Any

SCENARIOS = (
    "CLEAN",
    "PARTIAL_DELIVERY_OVERBILL",
    "PRICE_VARIANCE",
    "MISSING_GRN",
    "DUPLICATE_INVOICE",
)
SCENARIO_TO_DEPT = {
    "CLEAN": None,  # auto-approved, no department
    "PARTIAL_DELIVERY_OVERBILL": "Warehouse & Logistics",
    "PRICE_VARIANCE": "Procurement",
    "MISSING_GRN": "Warehouse & Logistics",
    "DUPLICATE_INVOICE": "Finance",
}


# ---------- Corpus ----------
def make_triplet(idx: int, scenario: str, rng: random.Random) -> dict:
    """Build a single DocumentTriplet conforming to docs/contracts.md."""
    assert scenario in SCENARIOS, scenario
    base_qty = 100
    base_price = 50.0
    invoice_qty = base_qty
    invoice_price = base_price
    grn_qty = base_qty

    if scenario == "PARTIAL_DELIVERY_OVERBILL":
        grn_qty = 75
    elif scenario == "PRICE_VARIANCE":
        invoice_price = round(base_price + rng.uniform(2.0, 8.0), 2)

    triplet = {
        "triplet_id": f"TRP-{idx:04d}",
        "scenario": scenario,
        "invoice": {
            "invoice_id": f"INV-{8800 + idx}",
            "vendor_name": "Apex Industrial Supplies",
            "lines": [{
                "item_code": "MTR-X2",
                "description": "Industrial Servo Motor X2",
                "qty": invoice_qty,
                "unit_price": invoice_price,
            }],
        },
        "po": {
            "po_id": f"PO-{4400 + idx}",
            "lines": [{
                "item_code": "MTR-X2",
                "qty": base_qty,
                "unit_price": base_price,
            }],
        },
        "grn": {
            "grn_id": f"GRN-{9900 + idx}",
            "lines": [{"item_code": "MTR-X2", "qty": grn_qty}],
        },
    }
    if scenario == "MISSING_GRN":
        triplet["grn"] = None
    return triplet


def build_corpus(size: int, seed: int = 2026) -> list[dict]:
    """Deterministically produce `size` triplets spread across all 5 scenarios."""
    rng = random.Random(seed)
    per = max(1, size // len(SCENARIOS))
    out: list[dict] = []
    idx = 1
    for scen in SCENARIOS:
        for _ in range(per):
            out.append(make_triplet(idx, scen, rng))
            idx += 1
    # top up remainder with CLEAN (matches contracts.md clean/auto-approve path)
    while len(out) < size:
        out.append(make_triplet(idx, "CLEAN", rng))
        idx += 1
    return out[:size]


# ---------- Adapters ----------
class BaseAdapter:
    name = "base"

    def investigate(self, triplet: dict) -> dict:  # pragma: no cover
        raise NotImplementedError

    def close(self) -> None:
        return None


class MockAdapter(BaseAdapter):
    """Deterministic in-process simulator.

    IMPORTANT: All latency/token/cost numbers produced here are SYNTHETIC
    constants, not measurements. They exist only to exercise the harness
    end-to-end before Prateek's /benchmark endpoint exists (Task #17).
    """

    # Synthetic per-mode token/cost profiles. NOT measured.
    PROFILES = {
        "naive": {
            "prompt_tokens": 680,
            "completion_tokens": 380,
            "base_latency_ms": 1300.0,
            "per_token_ms": 1.10,
            "cost_per_1k_prompt": 0.0035,
            "cost_per_1k_compl": 0.0105,
        },
        "tiered": {
            "prompt_tokens": 220,
            "completion_tokens": 140,
            "base_latency_ms": 420.0,
            "per_token_ms": 0.90,
            "cost_per_1k_prompt": 0.0035,
            "cost_per_1k_compl": 0.0105,
        },
    }

    def __init__(self, mode: str, seed: int = 2026):
        assert mode in self.PROFILES, mode
        self.mode = mode
        self.name = f"mock-{mode}"
        self._rng = random.Random(seed + (0 if mode == "naive" else 7))

    def investigate(self, triplet: dict) -> dict:
        scen = triplet["scenario"]

        # Tiered mode short-circuits CLEAN via deterministic gate: 0 tokens, 0 cost.
        if self.mode == "tiered" and scen == "CLEAN":
            tokens_in, tokens_out = 0, 0
            latency_ms = 2.4  # mock deterministic-gate overhead
            cost_usd = 0.0
            routing_path = "TIER_0_DETERMINISTIC"
        else:
            p = self.PROFILES[self.mode]
            tokens_in = p["prompt_tokens"]
            tokens_out = p["completion_tokens"]
            jitter = self._rng.uniform(0.85, 1.15)
            latency_ms = (p["base_latency_ms"] + p["per_token_ms"] * (tokens_in + tokens_out)) * jitter
            cost_usd = (
                (tokens_in / 1000.0) * p["cost_per_1k_prompt"]
                + (tokens_out / 1000.0) * p["cost_per_1k_compl"]
            )
            routing_path = "TIER_2_MULTI_AGENT"

        dept = SCENARIO_TO_DEPT[scen]

        ticket: dict[str, Any] = {
            "ticket_id": f"EXC-MOCK-{triplet['triplet_id']}",
            "invoice_id": triplet["invoice"]["invoice_id"],
            "po_id": triplet["po"]["po_id"],
            "grn_id": (triplet.get("grn") or {}).get("grn_id"),
            "vendor_name": triplet["invoice"]["vendor_name"],
            "status": "AUTO_APPROVED" if scen == "CLEAN" else "OPEN",
            "routing_path": routing_path,
            "exception_type": scen,
            "assigned_department": dept,
            "sla_hours_remaining": 0 if scen == "CLEAN" else 24,
            "confidence_score": 0.99 if scen == "CLEAN" else 0.96,
            "pii_redacted_fields": ["vendor_bank_iban", "contact_phone"],
            "root_cause_summary": f"[MOCK] {scen}",
            "line_item_diffs": [],
            "recommended_action": (
                "[MOCK] auto-approve" if scen == "CLEAN" else "[MOCK] hold payment"
            ),
            "drafted_communication": "[MOCK]",
            "telemetry": {
                "latency_ms": round(latency_ms, 1),
                "input_tokens": tokens_in,
                "output_tokens": tokens_out,
                "tokens_used": tokens_in + tokens_out,
                "estimated_cost_usd": round(cost_usd, 6),
                "naive_all_llm_cost_usd": None,  # populated only by live backend
                "model_used": (
                    "mock-tiered-reasoning-v1" if self.mode == "tiered"
                    else "mock-all-llm-v1"
                ),
            },
        }

        # Contract rule: non-CLEAN tickets must carry evidence.
        if scen != "CLEAN":
            grn_qty = 0 if scen == "MISSING_GRN" else (75 if scen == "PARTIAL_DELIVERY_OVERBILL" else 100)
            ticket["line_item_diffs"] = [{
                "item_code": "MTR-X2",
                "description": "Industrial Servo Motor X2",
                "po_qty": 100,
                "grn_qty": grn_qty,
                "invoice_qty": 100,
                "unit_price": 50.0,
                "variance_amount": 0.0,
            }]

        return ticket


def make_adapter(mode: str, source: str) -> BaseAdapter:
    if source == "mock":
        return MockAdapter(mode)
    if source == "live-http":
        raise SystemExit(
            "live-http adapter requires Prateek's /benchmark endpoint (Task #17). "
            "Set --url and re-run once it is live."
        )
    raise SystemExit(f"unknown --source: {source}")


# ---------- Aggregation ----------
def _pct(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    n = len(s)
    k = max(0, min(n - 1, int(round((p / 100.0) * (n - 1)))))
    return float(s[k])


def aggregate(rows: list[dict]) -> dict:
    out: dict[str, Any] = {"by_mode": {}}
    for mode in ("naive", "tiered"):
        rs = [r for r in rows if r["mode"] == mode]
        ok = [r for r in rs if r["ok"]]
        lat = [r["latency_ms"] for r in ok]
        cost = sum(r["cost_usd"] for r in ok)
        tin = sum(r["input_tokens"] for r in ok)
        tout = sum(r["output_tokens"] for r in ok)
        out["by_mode"][mode] = {
            "requests": len(rs),
            "success": len(ok),
            "failed": len(rs) - len(ok),
            "avg_latency_ms": round(sum(lat) / len(lat), 1) if lat else 0.0,
            "median_latency_ms": round(statistics.median(lat), 1) if lat else 0.0,
            "p95_latency_ms": round(_pct(lat, 95), 1),
            "p99_latency_ms": round(_pct(lat, 99), 1),
            "input_tokens_total": tin,
            "output_tokens_total": tout,
            "estimated_cost_usd_total": round(cost, 6),
            "cost_per_successful_exception_usd": (
                round(cost / len(ok), 6) if ok else 0.0
            ),
            "retries": 0,  # mock has no retries; live adapter reports real count
        }
    return out