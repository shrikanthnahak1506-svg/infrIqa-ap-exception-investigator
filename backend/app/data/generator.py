"""Deterministic synthetic AP document-triplet generator (Task #2).

The generator creates realistic-enough invoice, purchase-order and goods-receipt
triplets for demos and tests without using an API or network connection. Its default
100-record corpus follows the project distribution exactly:
60% clean, 15% partial-delivery overbills, 10% price variances, 10% missing
GRNs and 5% duplicate invoices.

Run from ``backend/``:

    python -m app.data.generator --out data/triplets.json --count 100 --seed 2026
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path

from app.contracts import (
    DocumentTriplet,
    GoodsReceiptNote,
    GRNLine,
    Invoice,
    InvoiceLine,
    POLine,
    PurchaseOrder,
    Scenario,
)

DEFAULT_SEED = 2026
DEFAULT_COUNT = 100
MIN_DEMO_COUNT = 50

SCENARIO_RATIOS: dict[Scenario, float] = {
    Scenario.CLEAN: 0.60,
    Scenario.PARTIAL_DELIVERY_OVERBILL: 0.15,
    Scenario.PRICE_VARIANCE: 0.10,
    Scenario.MISSING_GRN: 0.10,
    Scenario.DUPLICATE_INVOICE: 0.05,
}

_VENDORS = (
    "Apex Industrial Supplies",
    "Beacon Components Ltd.",
    "Cobalt Logistics Systems",
    "Delta Manufacturing Co.",
    "Evergreen Office Goods",
)
_ITEMS = (
    ("MTR-X2", "Industrial Servo Motor X2", 50.0),
    ("VAL-7", "High-pressure Control Valve", 125.0),
    ("SEN-A4", "Temperature Sensor Assembly", 38.0),
    ("CAB-12", "Shielded Control Cable", 12.5),
    ("BRG-9", "Precision Bearing Set", 74.0),
)


def scenario_counts(count: int) -> dict[Scenario, int]:
    """Return a largest-remainder allocation for the configured scenario ratios."""
    if count < 1:
        raise ValueError("count must be at least 1")

    exact = {scenario: count * ratio for scenario, ratio in SCENARIO_RATIOS.items()}
    counts = {scenario: int(value) for scenario, value in exact.items()}
    remaining = count - sum(counts.values())
    ranked = sorted(
        SCENARIO_RATIOS,
        key=lambda scenario: (exact[scenario] - counts[scenario], SCENARIO_RATIOS[scenario]),
        reverse=True,
    )
    for scenario in ranked[:remaining]:
        counts[scenario] += 1
    return counts


def _triplet(
    *,
    sequence: int,
    scenario: Scenario,
    rng: random.Random,
    invoice_id: str | None = None,
) -> DocumentTriplet:
    item_code, description, base_price = rng.choice(_ITEMS)
    vendor_name = rng.choice(_VENDORS)
    po_qty = rng.choice((20, 40, 50, 75, 100))
    po_price = round(base_price * rng.choice((0.95, 1.0, 1.05)), 2)
    invoice_qty = po_qty
    invoice_price = po_price
    grn_qty: float | None = po_qty

    if scenario is Scenario.PARTIAL_DELIVERY_OVERBILL:
        grn_qty = max(1, int(po_qty * rng.choice((0.50, 0.60, 0.75))))
    elif scenario is Scenario.PRICE_VARIANCE:
        invoice_price = round(po_price * rng.choice((1.04, 1.06, 1.10, 1.15)), 2)
    elif scenario is Scenario.MISSING_GRN:
        grn_qty = None

    invoice = Invoice(
        invoice_id=invoice_id or f"INV-{8800 + sequence:04d}",
        vendor_name=vendor_name,
        lines=[
            InvoiceLine(
                item_code=item_code,
                description=description,
                qty=invoice_qty,
                unit_price=invoice_price,
            )
        ],
        # Deliberately include structured PII in a predictable subset so end-to-end
        # redaction and telemetry tests exercise the real guardrail.
        vendor_bank_iban="DE89370400440532013000" if sequence % 7 == 0 else None,
        contact_phone="+49 30 1234 5678" if sequence % 11 == 0 else None,
        tax_id="ABCDE1234F" if sequence % 13 == 0 else None,
    )
    po = PurchaseOrder(
        po_id=f"PO-{4400 + sequence:04d}",
        lines=[POLine(item_code=item_code, qty=po_qty, unit_price=po_price)],
    )
    grn = (
        None
        if grn_qty is None
        else GoodsReceiptNote(
            grn_id=f"GRN-{9900 + sequence:04d}",
            lines=[GRNLine(item_code=item_code, qty=grn_qty)],
        )
    )
    return DocumentTriplet(
        triplet_id=f"TRP-{sequence:04d}",
        scenario=scenario,
        invoice=invoice,
        po=po,
        grn=grn,
    )


def generate_triplets(count: int = DEFAULT_COUNT, seed: int = DEFAULT_SEED) -> list[DocumentTriplet]:
    """Generate a deterministic corpus.

    Duplicate invoices are intentionally appended after their original clean invoice,
    so processing the returned list sequentially exercises duplicate detection.
    """
    counts = scenario_counts(count)
    rng = random.Random(seed)
    triplets: list[DocumentTriplet] = []
    sequence = 1

    clean_triplets: list[DocumentTriplet] = []
    for _ in range(counts[Scenario.CLEAN]):
        triplet = _triplet(sequence=sequence, scenario=Scenario.CLEAN, rng=rng)
        clean_triplets.append(triplet)
        triplets.append(triplet)
        sequence += 1

    for scenario in (
        Scenario.PARTIAL_DELIVERY_OVERBILL,
        Scenario.PRICE_VARIANCE,
        Scenario.MISSING_GRN,
    ):
        for _ in range(counts[scenario]):
            triplets.append(_triplet(sequence=sequence, scenario=scenario, rng=rng))
            sequence += 1

    if counts[Scenario.DUPLICATE_INVOICE] and not clean_triplets:
        raise ValueError("a duplicate-invoice corpus requires at least one clean source invoice")
    for duplicate_index in range(counts[Scenario.DUPLICATE_INVOICE]):
        source = clean_triplets[duplicate_index % len(clean_triplets)]
        duplicate = _triplet(
            sequence=sequence,
            scenario=Scenario.DUPLICATE_INVOICE,
            rng=rng,
            invoice_id=source.invoice.invoice_id,
        )
        # Keep the vendor and line evidence identical to the already processed invoice.
        duplicate = duplicate.model_copy(
            update={
                "invoice": source.invoice.model_copy(deep=True),
                "po": source.po.model_copy(deep=True),
                "grn": source.grn.model_copy(deep=True) if source.grn else None,
            }
        )
        triplets.append(duplicate)
        sequence += 1

    validate_dataset(triplets, expected_count=count)
    return triplets


def distribution(triplets: list[DocumentTriplet]) -> dict[Scenario, int]:
    """Count scenarios while rejecting payloads that omit a scenario label."""
    counts: Counter[Scenario] = Counter()
    for triplet in triplets:
        if triplet.scenario is None:
            raise ValueError(f"{triplet.triplet_id} has no scenario")
        counts[triplet.scenario] += 1
    return {scenario: counts[scenario] for scenario in SCENARIO_RATIOS}


def validate_dataset(triplets: list[DocumentTriplet], expected_count: int | None = None) -> None:
    """Validate schema, unique triplet ids and the deterministic distribution."""
    if expected_count is not None and len(triplets) != expected_count:
        raise ValueError(f"expected {expected_count} triplets, found {len(triplets)}")
    triplet_ids = [triplet.triplet_id for triplet in triplets]
    if len(set(triplet_ids)) != len(triplet_ids):
        raise ValueError("triplet_id values must be unique")

    # Round-trip every record through the authoritative Pydantic contract.
    for triplet in triplets:
        DocumentTriplet.model_validate_json(triplet.model_dump_json())

    expected = scenario_counts(len(triplets))
    actual = distribution(triplets)
    if actual != expected:
        raise ValueError(f"unexpected scenario distribution: expected {expected}, found {actual}")


def write_dataset(
    path: str | Path,
    count: int = DEFAULT_COUNT,
    seed: int = DEFAULT_SEED,
) -> list[DocumentTriplet]:
    """Generate and write a JSON array, returning the in-memory models as well."""
    triplets = generate_triplets(count=count, seed=seed)
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps([triplet.model_dump(mode="json") for triplet in triplets], indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return triplets


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="data/synthetic_triplets.json", help="JSON file to create")
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT, help="number of triplets (minimum 50)")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="deterministic random seed")
    args = parser.parse_args()
    if args.count < MIN_DEMO_COUNT:
        parser.error(f"--count must be at least {MIN_DEMO_COUNT}")

    triplets = write_dataset(args.out, count=args.count, seed=args.seed)
    print(f"wrote {len(triplets)} deterministic triplets to {Path(args.out)}")
    print({scenario.value: amount for scenario, amount in distribution(triplets).items()})


if __name__ == "__main__":
    main()
