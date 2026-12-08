# Shared Data Contracts

Owner: Lidiya (Task 1). Published as JSON Schema and Pydantic models. Backend and frontend build against these.

## DocumentTriplet

One invoice, its purchase order, and its goods receipt note.

```json
{
  "triplet_id": "TRP-0001",
  "scenario": "CLEAN | PARTIAL_DELIVERY_OVERBILL | PRICE_VARIANCE | MISSING_GRN | DUPLICATE_INVOICE",
  "invoice": { "invoice_id": "INV-8841", "vendor_name": "Apex Industrial Supplies", "lines": [{"item_code": "MTR-X2", "description": "Industrial Servo Motor X2", "qty": 100, "unit_price": 50.0}] },
  "po":      { "po_id": "PO-4410", "lines": [{"item_code": "MTR-X2", "qty": 100, "unit_price": 50.0}] },
  "grn":     { "grn_id": "GRN-9920", "lines": [{"item_code": "MTR-X2", "qty": 75}] }
}
```

`grn` is `null` for the MISSING_GRN scenario. The invoice may also carry `vendor_bank_iban`, `contact_phone` and `tax_id`. These are always redacted before any LLM call.

## ExceptionTicket

```json
{
  "ticket_id": "EXC-2026-001",
  "invoice_id": "INV-8841",
  "po_id": "PO-4410",
  "grn_id": "GRN-9920",
  "vendor_name": "Apex Industrial Supplies",
  "status": "OPEN",
  "routing_path": "TIER_2_MULTI_AGENT",
  "exception_type": "PARTIAL_DELIVERY_OVERBILL",
  "assigned_department": "Warehouse & Logistics",
  "sla_hours_remaining": 24,
  "confidence_score": 0.96,
  "pii_redacted_fields": ["vendor_bank_iban", "contact_phone"],
  "root_cause_summary": "Invoice bills for 100 units ($5,000), while GRN-9920 confirms only 75 units received ($3,750). Net variance: $1,250.",
  "line_item_diffs": [
    {
      "item_code": "MTR-X2",
      "description": "Industrial Servo Motor X2",
      "po_qty": 100,
      "grn_qty": 75,
      "invoice_qty": 100,
      "unit_price": 50.0,
      "variance_amount": 1250.0
    }
  ],
  "recommended_action": "Hold $1,250 payment; issue credit memo request referencing GRN-9920.",
  "drafted_communication": "Subject: Quantity Discrepancy on INV-8841 / PO-4410...",
  "telemetry": {
    "latency_ms": 1420,
    "tokens_used": 680,
    "estimated_cost_usd": 0.0018,
    "naive_all_llm_cost_usd": 0.0145,
    "model_used": "tiered-reasoning-v1"
  }
}
```

Rules:
- `status`: OPEN, ON_HOLD, ESCALATED, RESOLVED, AUTO_APPROVED.
- `routing_path`: TIER_0_DETERMINISTIC (clean, zero LLM cost) or TIER_2_MULTI_AGENT.
- `assigned_department`: Procurement, Warehouse & Logistics, or Finance.
- `exception_type` also includes `UNORDERED_ITEM` (invoice line not on the PO), routed to Procurement.
- A ticket without evidence (`line_item_diffs` empty for a quantity, price or unordered-item exception) is rejected.
- `grn_id` is `null` for MISSING_GRN.
- `line_item_diffs[]` may include `po_unit_price` (the PO price, for price variances). `po_qty` and `grn_qty` may be `null`.
- `status` is `ESCALATED` when `confidence_score` is below 0.6. That includes every ticket where the model answer was rejected or no model was available (confidence is capped at 0.5 in those cases).
- Invoice and PO must each have at least one line. Malformed documents are not turned into tickets: `Pipeline.process_payload` returns `NEEDS_REVIEW` with readable reasons.
- Routing: Partial delivery and Missing GRN go to Warehouse & Logistics (SLA 24h). Price variance and Unordered item go to Procurement (48h). Duplicate invoice goes to Finance (12h).

## TelemetryLog

```json
{
  "log_id": "TEL-000001",
  "ticket_id": "EXC-2026-001",
  "stage": "match_gate | redaction | investigator | router | drafter | fallback",
  "latency_ms": 310,
  "tokens_used": 220,
  "estimated_cost_usd": 0.0006,
  "model_used": "tiered-reasoning-v1",
  "naive_all_llm_cost_usd": 0.0,
  "pii_redaction_events": 2,
  "fallback_triggered": false,
  "created_at": "2026-12-04T10:15:00Z"
}
```

## Source of truth

The Pydantic models in ackend/app/contracts.py are authoritative. JSON Schemas are generated into docs/schemas/ with python -m app.export_schemas (run from ackend/). CI fails if they are out of date.
