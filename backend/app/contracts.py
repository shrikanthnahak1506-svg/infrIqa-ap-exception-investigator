"""Shared data contracts (Task 1). Mirrors docs/contracts.md.

Backend, database and frontend all build against these models. JSON Schema files
are generated into docs/schemas/ by `python -m app.export_schemas`.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Scenario(str, Enum):
    CLEAN = "CLEAN"
    PARTIAL_DELIVERY_OVERBILL = "PARTIAL_DELIVERY_OVERBILL"
    PRICE_VARIANCE = "PRICE_VARIANCE"
    MISSING_GRN = "MISSING_GRN"
    DUPLICATE_INVOICE = "DUPLICATE_INVOICE"


class ExceptionType(str, Enum):
    PARTIAL_DELIVERY_OVERBILL = "PARTIAL_DELIVERY_OVERBILL"
    PRICE_VARIANCE = "PRICE_VARIANCE"
    MISSING_GRN = "MISSING_GRN"
    DUPLICATE_INVOICE = "DUPLICATE_INVOICE"
    UNORDERED_ITEM = "UNORDERED_ITEM"


class TicketStatus(str, Enum):
    OPEN = "OPEN"
    ON_HOLD = "ON_HOLD"
    ESCALATED = "ESCALATED"
    RESOLVED = "RESOLVED"
    AUTO_APPROVED = "AUTO_APPROVED"


class RoutingPath(str, Enum):
    TIER_0_DETERMINISTIC = "TIER_0_DETERMINISTIC"
    TIER_2_MULTI_AGENT = "TIER_2_MULTI_AGENT"


class Department(str, Enum):
    PROCUREMENT = "Procurement"
    WAREHOUSE = "Warehouse & Logistics"
    FINANCE = "Finance"


class Stage(str, Enum):
    MATCH_GATE = "match_gate"
    REDACTION = "redaction"
    INVESTIGATOR = "investigator"
    ROUTER = "router"
    DRAFTER = "drafter"
    FALLBACK = "fallback"


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", use_enum_values=False)


# ---------------------------------------------------------------- documents


class InvoiceLine(_Model):
    item_code: str
    description: str = ""
    qty: float = Field(ge=0)
    unit_price: float = Field(ge=0)


class Invoice(_Model):
    invoice_id: str
    vendor_name: str
    lines: list[InvoiceLine] = Field(min_length=1)
    # PII / bank details. Always redacted before any LLM call.
    vendor_bank_iban: str | None = None
    contact_phone: str | None = None
    tax_id: str | None = None


class POLine(_Model):
    item_code: str
    qty: float = Field(ge=0)
    unit_price: float = Field(ge=0)


class PurchaseOrder(_Model):
    po_id: str
    lines: list[POLine] = Field(min_length=1)


class GRNLine(_Model):
    item_code: str
    qty: float = Field(ge=0)


class GoodsReceiptNote(_Model):
    grn_id: str
    lines: list[GRNLine]


class DocumentTriplet(_Model):
    """One invoice, its purchase order and its goods receipt note.

    `grn` is None when nothing was received (MISSING_GRN scenario).
    """

    triplet_id: str
    scenario: Scenario | None = None
    invoice: Invoice
    po: PurchaseOrder
    grn: GoodsReceiptNote | None = None


# ---------------------------------------------------------------- tickets


class LineItemDiff(_Model):
    item_code: str
    description: str = ""
    po_qty: float | None = None
    grn_qty: float | None = None
    invoice_qty: float
    po_unit_price: float | None = None
    unit_price: float
    variance_amount: float


class Telemetry(_Model):
    latency_ms: int = Field(ge=0)
    tokens_used: int = Field(ge=0)
    estimated_cost_usd: float = Field(ge=0)
    naive_all_llm_cost_usd: float = Field(ge=0)
    model_used: str


_EVIDENCE_REQUIRED = {
    ExceptionType.PARTIAL_DELIVERY_OVERBILL,
    ExceptionType.PRICE_VARIANCE,
    ExceptionType.UNORDERED_ITEM,
}


class ExceptionTicket(_Model):
    ticket_id: str
    invoice_id: str
    po_id: str
    grn_id: str | None = None
    vendor_name: str
    status: TicketStatus = TicketStatus.OPEN
    routing_path: RoutingPath = RoutingPath.TIER_2_MULTI_AGENT
    exception_type: ExceptionType
    assigned_department: Department
    sla_hours_remaining: int = Field(ge=0)
    confidence_score: float = Field(ge=0, le=1)
    pii_redacted_fields: list[str] = Field(default_factory=list)
    root_cause_summary: str = Field(min_length=1)
    line_item_diffs: list[LineItemDiff] = Field(default_factory=list)
    recommended_action: str = Field(min_length=1)
    drafted_communication: str = Field(min_length=1)
    telemetry: Telemetry

    @model_validator(mode="after")
    def _require_evidence(self) -> ExceptionTicket:
        if self.exception_type in _EVIDENCE_REQUIRED and not self.line_item_diffs:
            raise ValueError(f"{self.exception_type.value} tickets require line_item_diffs as evidence")
        return self


class TelemetryLog(_Model):
    log_id: str
    ticket_id: str | None = None
    stage: Stage
    latency_ms: int = Field(ge=0)
    tokens_used: int = Field(ge=0, default=0)
    estimated_cost_usd: float = Field(ge=0, default=0.0)
    naive_all_llm_cost_usd: float = Field(ge=0, default=0.0)
    model_used: str = "none"
    pii_redaction_events: int = Field(ge=0, default=0)
    fallback_triggered: bool = False
    created_at: datetime
