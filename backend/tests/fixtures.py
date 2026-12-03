"""Hand-built triplets for tests. Prateek's synthetic generator provides the full 50+ dataset."""

from __future__ import annotations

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

IBAN = "DE89370400440532013000"
PHONE = "+49 30 1234 5678"
TAX_ID = "DE123456789"


def make_triplet(
    *,
    invoice_id: str = "INV-8841",
    po_qty: float = 100,
    po_price: float = 50.0,
    grn_qty: float | None = 100,
    inv_qty: float = 100,
    inv_price: float = 50.0,
    scenario: Scenario | None = None,
    item_code: str = "MTR-X2",
    extra_invoice_lines: list[InvoiceLine] | None = None,
) -> DocumentTriplet:
    lines = [
        InvoiceLine(item_code=item_code, description="Industrial Servo Motor X2", qty=inv_qty, unit_price=inv_price)
    ]
    lines += extra_invoice_lines or []
    grn = None
    if grn_qty is not None:
        grn = GoodsReceiptNote(grn_id="GRN-9920", lines=[GRNLine(item_code=item_code, qty=grn_qty)])
    return DocumentTriplet(
        triplet_id="TRP-0001",
        scenario=scenario,
        invoice=Invoice(
            invoice_id=invoice_id,
            vendor_name="Apex Industrial Supplies",
            lines=lines,
            vendor_bank_iban=IBAN,
            contact_phone=PHONE,
            tax_id=TAX_ID,
        ),
        po=PurchaseOrder(po_id="PO-4410", lines=[POLine(item_code=item_code, qty=po_qty, unit_price=po_price)]),
        grn=grn,
    )


def clean() -> DocumentTriplet:
    return make_triplet(scenario=Scenario.CLEAN)


def partial_delivery() -> DocumentTriplet:
    return make_triplet(grn_qty=75, scenario=Scenario.PARTIAL_DELIVERY_OVERBILL)


def price_variance() -> DocumentTriplet:
    return make_triplet(inv_price=55.0, scenario=Scenario.PRICE_VARIANCE)


def missing_grn() -> DocumentTriplet:
    return make_triplet(grn_qty=None, scenario=Scenario.MISSING_GRN)


def duplicate() -> DocumentTriplet:
    return make_triplet(scenario=Scenario.DUPLICATE_INVOICE)
