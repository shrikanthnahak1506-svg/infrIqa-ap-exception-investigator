"""Pre-inference PII and bank-detail redaction (Task 6).

Nothing leaves the process for an external LLM without passing through here.
Structured invoice fields are masked by field name. Free text is masked by
pattern (best effort) so drafted prompts and notes are covered as well.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from app.contracts import DocumentTriplet

# Order matters: more specific patterns first so they win over generic digit runs.
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("iban", re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b")),
    ("tax_id", re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b")),  # India GSTIN
    ("tax_id", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")),  # India PAN
    ("tax_id", re.compile(r"\b\d{2}-\d{7}\b")),  # US EIN
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
    ("phone", re.compile(r"(?<![\w-])(?:\+\d{1,3}[\s.-]?)?\(?\d{2,4}\)?[\s.-]\d{3,4}[\s.-]\d{3,4}(?!\w)")),
    ("account_number", re.compile(r"(?<![\w-])\d{9,18}(?![\w-])")),
]

_STRUCTURED_FIELDS = ("vendor_bank_iban", "contact_phone", "tax_id")


def _mask(label: str) -> str:
    return f"[REDACTED:{label}]"


def redact_text(text: str) -> tuple[str, Counter[str]]:
    """Mask PII patterns in free text. Returns the masked text and counts by label."""
    counts: Counter[str] = Counter()
    for label, pattern in _PATTERNS:
        text, n = pattern.subn(_mask(label), text)
        if n:
            counts[label] += n
    return text, counts


@dataclass(frozen=True)
class RedactionResult:
    triplet: DocumentTriplet
    redacted_fields: list[str]

    @property
    def events(self) -> int:
        return len(self.redacted_fields)


def redact_triplet(triplet: DocumentTriplet) -> RedactionResult:
    """Return a copy of the triplet with bank and personal fields masked."""
    invoice = triplet.invoice.model_copy(deep=True)
    redacted: list[str] = []
    for name in _STRUCTURED_FIELDS:
        if getattr(invoice, name) is not None:
            setattr(invoice, name, _mask(name))
            redacted.append(name)
    return RedactionResult(triplet=triplet.model_copy(update={"invoice": invoice}), redacted_fields=redacted)
