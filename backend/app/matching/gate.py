"""Deterministic 3-way match gate (Task 3).

Pure Python. No LLM, no network, no randomness. Clean triplets stop here at zero
LLM cost. Anything else is returned with a typed exception code and line-level
evidence for the agent swarm.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, field

from app.contracts import DocumentTriplet, ExceptionType, LineItemDiff

DEFAULT_PRICE_TOLERANCE_PCT = 2.0
QUANTITY_TOLERANCE = 0.0
_EPS = 1e-9


@dataclass(frozen=True)
class MatchResult:
    is_clean: bool
    exception_type: ExceptionType | None = None
    line_diffs: list[LineItemDiff] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)

    @property
    def total_variance(self) -> float:
        return round(sum(d.variance_amount for d in self.line_diffs), 2)


_CLEAN = MatchResult(is_clean=True)


def evaluate(
    triplet: DocumentTriplet,
    seen_invoice_ids: Collection[str] = frozenset(),
    price_tolerance_pct: float = DEFAULT_PRICE_TOLERANCE_PCT,
) -> MatchResult:
    """Compare invoice, PO and GRN.

    Rules, in priority order:
    1. Invoice id already processed -> DUPLICATE_INVOICE.
    2. No GRN -> MISSING_GRN.
    3. Per invoice line: billed qty above min(PO qty, GRN qty) is a quantity
       overbill (zero tolerance). Unit price more than `price_tolerance_pct`
       away from the PO price is a price variance. A line not on the PO is
       an unordered item.
    Billing less than was received is not an exception.
    """
    invoice, po, grn = triplet.invoice, triplet.po, triplet.grn

    if invoice.invoice_id in seen_invoice_ids:
        return MatchResult(
            is_clean=False,
            exception_type=ExceptionType.DUPLICATE_INVOICE,
            evidence=[f"Invoice {invoice.invoice_id} was already processed."],
        )

    po_lines = {line.item_code: line for line in po.lines}

    if grn is None:
        diffs = [
            LineItemDiff(
                item_code=line.item_code,
                description=line.description,
                po_qty=po_lines[line.item_code].qty if line.item_code in po_lines else None,
                grn_qty=None,
                invoice_qty=line.qty,
                po_unit_price=po_lines[line.item_code].unit_price if line.item_code in po_lines else None,
                unit_price=line.unit_price,
                variance_amount=round(line.qty * line.unit_price, 2),
            )
            for line in invoice.lines
        ]
        return MatchResult(
            is_clean=False,
            exception_type=ExceptionType.MISSING_GRN,
            line_diffs=diffs,
            evidence=[f"No goods receipt found for {po.po_id}; invoice {invoice.invoice_id} cannot be matched."],
        )

    grn_qty_by_item: dict[str, float] = {}
    for line in grn.lines:
        grn_qty_by_item[line.item_code] = grn_qty_by_item.get(line.item_code, 0.0) + line.qty

    diffs: list[LineItemDiff] = []
    evidence: list[str] = []
    has_qty = has_price = has_unordered = False

    for line in invoice.lines:
        po_line = po_lines.get(line.item_code)
        grn_qty = grn_qty_by_item.get(line.item_code, 0.0)

        if po_line is None:
            has_unordered = True
            diffs.append(
                LineItemDiff(
                    item_code=line.item_code,
                    description=line.description,
                    po_qty=None,
                    grn_qty=grn_qty,
                    invoice_qty=line.qty,
                    po_unit_price=None,
                    unit_price=line.unit_price,
                    variance_amount=round(line.qty * line.unit_price, 2),
                )
            )
            evidence.append(f"{line.item_code} is billed on {invoice.invoice_id} but is not on {po.po_id}.")
            continue

        billable_qty = min(po_line.qty, grn_qty)
        qty_over = max(line.qty - billable_qty - QUANTITY_TOLERANCE, 0.0)
        price_delta = line.unit_price - po_line.unit_price
        price_off = abs(price_delta) > po_line.unit_price * price_tolerance_pct / 100 + _EPS

        if qty_over <= 0 and not price_off:
            continue

        variance = 0.0
        if qty_over > 0:
            has_qty = True
            variance += qty_over * line.unit_price
            evidence.append(f"{line.item_code}: billed {line.qty:g}, PO {po_line.qty:g}, received {grn_qty:g}.")
        if price_off:
            has_price = True
            variance += price_delta * min(line.qty, billable_qty)
            evidence.append(
                f"{line.item_code}: invoice unit price {line.unit_price:.2f} vs PO {po_line.unit_price:.2f}."
            )
        diffs.append(
            LineItemDiff(
                item_code=line.item_code,
                description=line.description,
                po_qty=po_line.qty,
                grn_qty=grn_qty,
                invoice_qty=line.qty,
                po_unit_price=po_line.unit_price,
                unit_price=line.unit_price,
                variance_amount=round(variance, 2),
            )
        )

    if not diffs:
        return _CLEAN

    if has_qty:
        kind = ExceptionType.PARTIAL_DELIVERY_OVERBILL
    elif has_unordered:
        kind = ExceptionType.UNORDERED_ITEM
    elif has_price:
        kind = ExceptionType.PRICE_VARIANCE
    else:  # pragma: no cover - diffs imply one of the flags
        return _CLEAN
    return MatchResult(is_clean=False, exception_type=kind, line_diffs=diffs, evidence=evidence)
