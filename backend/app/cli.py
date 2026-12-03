"""Demo entry point: run sample triplets through the pipeline with the fake LLM.

    python -m app.cli demo

The FastAPI service (Prateek, Task 8) replaces this as the container entry point.
"""

from __future__ import annotations

import sys

from app.agents.llm import FakeLLM
from app.contracts import (
    DocumentTriplet,
    GoodsReceiptNote,
    GRNLine,
    Invoice,
    InvoiceLine,
    POLine,
    PurchaseOrder,
)
from app.pipeline import Pipeline
from app.routing import ModelRouter


def _triplet(invoice_id: str, *, grn_qty: float | None, inv_price: float = 50.0) -> DocumentTriplet:
    grn = (
        GoodsReceiptNote(grn_id="GRN-9920", lines=[GRNLine(item_code="MTR-X2", qty=grn_qty)])
        if grn_qty is not None
        else None
    )
    return DocumentTriplet(
        triplet_id=f"TRP-{invoice_id}",
        invoice=Invoice(
            invoice_id=invoice_id,
            vendor_name="Apex Industrial Supplies",
            lines=[
                InvoiceLine(item_code="MTR-X2", description="Industrial Servo Motor X2", qty=100, unit_price=inv_price)
            ],
            vendor_bank_iban="DE89370400440532013000",
            contact_phone="+49 30 1234 5678",
        ),
        po=PurchaseOrder(po_id="PO-4410", lines=[POLine(item_code="MTR-X2", qty=100, unit_price=50.0)]),
        grn=grn,
    )


def demo() -> None:
    pipeline = Pipeline(ModelRouter(FakeLLM("fake-light"), FakeLLM("fake-reasoning")))
    samples = [
        _triplet("INV-1001", grn_qty=100),
        _triplet("INV-8841", grn_qty=75),
        _triplet("INV-1003", grn_qty=100, inv_price=55.0),
        _triplet("INV-1004", grn_qty=None),
    ]
    for triplet in samples:
        result = pipeline.process(triplet)
        if result.ticket is None:
            print(f"{triplet.invoice.invoice_id}: AUTO_APPROVED (0 LLM calls)")
            continue
        t = result.ticket
        print(
            f"{t.invoice_id}: {t.exception_type.value} -> {t.assigned_department.value} "
            f"(SLA {t.sla_hours_remaining}h, confidence {t.confidence_score}, "
            f"cost ${t.telemetry.estimated_cost_usd:.4f} vs naive ${t.telemetry.naive_all_llm_cost_usd:.4f})"
        )
        print(f"  {t.root_cause_summary}")


if __name__ == "__main__":
    if sys.argv[1:] == ["demo"]:
        demo()
    else:
        print("usage: python -m app.cli demo")
        raise SystemExit(2)
