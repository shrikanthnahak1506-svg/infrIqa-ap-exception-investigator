"""Deterministic text builders.

They produce the evidence-cited fallback wording the agents use when an LLM answer
is rejected, the fake test LLM's output, and the recommended action (never left
to a model, so payment holds are predictable).
"""

from __future__ import annotations

from typing import Any

Facts = dict[str, Any]

CONFIDENCE_BY_TYPE = {
    "PARTIAL_DELIVERY_OVERBILL": 0.96,
    "PRICE_VARIANCE": 0.95,
    "MISSING_GRN": 0.9,
    "DUPLICATE_INVOICE": 0.93,
    "UNORDERED_ITEM": 0.88,
}

SUBJECTS = {
    "PARTIAL_DELIVERY_OVERBILL": "Quantity Discrepancy on",
    "PRICE_VARIANCE": "Unit Price Variance on",
    "MISSING_GRN": "Missing Goods Receipt for",
    "DUPLICATE_INVOICE": "Duplicate Invoice",
    "UNORDERED_ITEM": "Unordered Item on",
}

# Types where the next step is a note to the vendor. The rest are internal briefs.
VENDOR_FACING = {"PARTIAL_DELIVERY_OVERBILL", "PRICE_VARIANCE", "DUPLICATE_INVOICE"}


def money(value: float) -> str:
    return f"${value:,.2f}"


def deterministic_summary(facts: Facts) -> str:
    kind = facts["exception_type"]
    inv, po, grn = facts["invoice_id"], facts["po_id"], facts.get("grn_id")
    diffs = facts["line_item_diffs"]
    total = money(facts["total_variance"])

    if kind == "DUPLICATE_INVOICE":
        return f"Invoice {inv} was already processed. Paying it again would duplicate {money(facts['invoice_total'])}."
    if kind == "MISSING_GRN":
        items = ", ".join(d["item_code"] for d in diffs)
        return (
            f"Invoice {inv} against {po} has no goods receipt. Unmatched lines: {items}, worth {total} "
            f"in total, cannot be matched until delivery is confirmed."
        )

    parts = []
    for d in diffs:
        if kind == "PARTIAL_DELIVERY_OVERBILL":
            parts.append(
                f"Invoice {inv} bills {d['invoice_qty']:g} units of {d['item_code']} at "
                f"{money(d['unit_price'])}, while {po} allows {d['po_qty']:g} and {grn} confirms "
                f"{d['grn_qty']:g} received."
            )
        elif kind == "PRICE_VARIANCE":
            parts.append(
                f"Invoice {inv} prices {d['item_code']} at {money(d['unit_price'])}, "
                f"but {po} agreed {money(d['po_unit_price'])}."
            )
        else:  # UNORDERED_ITEM
            parts.append(f"Invoice {inv} bills {d['item_code']}, which is not on {po}.")
    return " ".join(parts) + f" Net variance: {total}."


def recommended_action(facts: Facts) -> str:
    kind = facts["exception_type"]
    total = money(facts["total_variance"])
    if kind == "PARTIAL_DELIVERY_OVERBILL":
        return f"Hold {total} payment; issue credit memo request referencing {facts['grn_id']}."
    if kind == "PRICE_VARIANCE":
        return f"Hold {total} payment; Procurement to confirm contract price against {facts['po_id']} before release."
    if kind == "MISSING_GRN":
        return "Hold payment; Warehouse to confirm delivery and issue a GRN."
    if kind == "DUPLICATE_INVOICE":
        return f"Block payment; invoice {facts['invoice_id']} was already processed."
    return f"Hold {total} payment; Procurement to confirm the item against {facts['po_id']}."


def routing_rationale(facts: Facts, department: str) -> str:
    return f"{facts['exception_type']} on {facts['invoice_id']} is owned by {department} under the routing policy."


def draft_communication(facts: Facts, summary: str, action: str) -> str:
    kind = facts["exception_type"]
    inv, po = facts["invoice_id"], facts["po_id"]
    subject_prefix = SUBJECTS[kind]
    subject = (
        f"Subject: {subject_prefix} {inv}" if kind == "DUPLICATE_INVOICE" else f"Subject: {subject_prefix} {inv} / {po}"
    )
    if kind in VENDOR_FACING:
        greeting = f"Dear {facts['vendor_name']} team,"
        closing = "Please confirm or send a corrected document.\n\nRegards,\nAccounts Payable"
    else:
        greeting = "Hello,"
        closing = "Please confirm so payment can proceed.\n\nRegards,\nAccounts Payable"
    return f"{subject}\n\n{greeting}\n\n{summary}\n\nNext step: {action}\n\n{closing}"
