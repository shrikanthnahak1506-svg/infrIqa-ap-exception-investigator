"""Stable-MVP stretch helpers: split receipts, vendor profiles and audit packets (Task #24)."""

from __future__ import annotations

from collections import defaultdict

from app.contracts import DocumentTriplet, GoodsReceiptNote, GRNLine, Invoice, PurchaseOrder
from app.matching.gate import MatchResult, evaluate


def reconcile_split_shipments(
    *,
    triplet_id: str,
    invoice: Invoice,
    po: PurchaseOrder,
    receipts: list[GoodsReceiptNote],
) -> tuple[DocumentTriplet, MatchResult]:
    """Aggregate multiple GRNs for one PO, then reuse the deterministic match gate.

    The returned synthetic GRN retains all source receipt IDs in deterministic order,
    which makes the reconciliation evidence exportable and easy to inspect.
    """
    if not receipts:
        raise ValueError("at least one goods receipt is required")

    quantities: dict[str, float] = defaultdict(float)
    for receipt in receipts:
        for line in receipt.lines:
            quantities[line.item_code] += line.qty
    source_ids = sorted(receipt.grn_id for receipt in receipts)
    aggregate = GoodsReceiptNote(
        grn_id="+".join(source_ids),
        lines=[GRNLine(item_code=item_code, qty=qty) for item_code, qty in sorted(quantities.items())],
    )
    triplet = DocumentTriplet(
        triplet_id=triplet_id,
        invoice=invoice,
        po=po,
        grn=aggregate,
    )
    return triplet, evaluate(triplet)
