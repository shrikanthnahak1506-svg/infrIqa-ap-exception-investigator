import pytest

from app.guardrails.redaction import redact_text, redact_triplet
from tests import fixtures


def test_structured_pii_fields_are_masked_and_reported():
    result = redact_triplet(fixtures.partial_delivery())
    inv = result.triplet.invoice
    assert inv.vendor_bank_iban == "[REDACTED:vendor_bank_iban]"
    assert inv.contact_phone == "[REDACTED:contact_phone]"
    assert inv.tax_id == "[REDACTED:tax_id]"
    assert result.redacted_fields == ["vendor_bank_iban", "contact_phone", "tax_id"]
    assert result.events == 3


def test_original_triplet_is_not_mutated():
    original = fixtures.partial_delivery()
    redact_triplet(original)
    assert original.invoice.vendor_bank_iban == fixtures.IBAN


def test_no_raw_pii_survives_in_serialised_output():
    dumped = redact_triplet(fixtures.price_variance()).triplet.model_dump_json()
    for secret in (fixtures.IBAN, fixtures.PHONE, fixtures.TAX_ID):
        assert secret not in dumped


def test_business_data_is_untouched():
    result = redact_triplet(fixtures.partial_delivery())
    assert result.triplet.invoice.invoice_id == "INV-8841"
    assert result.triplet.invoice.vendor_name == "Apex Industrial Supplies"
    assert result.triplet.invoice.lines == fixtures.partial_delivery().invoice.lines


def test_absent_fields_are_not_reported():
    triplet = fixtures.clean()
    triplet.invoice.contact_phone = None
    assert "contact_phone" not in redact_triplet(triplet).redacted_fields


@pytest.mark.parametrize(
    ("text", "label"),
    [
        ("Pay to DE89370400440532013000 today", "iban"),
        ("GB82WEST12345698765432 is the account", "iban"),
        ("Call +49 30 1234 5678 for details", "phone"),
        ("Call (415) 555-2671 for details", "phone"),
        ("GSTIN 27AAPFU0939F1ZV applies", "tax_id"),
        ("PAN ABCDE1234F on file", "tax_id"),
        ("EIN 12-3456789 on file", "tax_id"),
        ("Mail ap.contact@apex-supplies.com please", "email"),
        ("Account 123456789012 at the bank", "account_number"),
    ],
)
def test_free_text_pii_is_masked(text, label):
    redacted, counts = redact_text(text)
    assert f"[REDACTED:{label}]" in redacted
    assert counts[label] == 1


@pytest.mark.parametrize(
    "text",
    [
        "Invoice INV-8841 against PO-4410 and GRN-9920",
        "Net variance: $1,250.00 on 100 units at $50.00",
        "Due 2026-12-04, received 2026-12-01",
        "Latency 1420 ms, 680 tokens",
        "SKU MTR-X2 Industrial Servo Motor X2",
    ],
)
def test_business_text_is_not_over_redacted(text):
    redacted, counts = redact_text(text)
    assert redacted == text
    assert sum(counts.values()) == 0


def test_redact_text_counts_every_occurrence():
    redacted, counts = redact_text("a@b.com and c@d.org")
    assert redacted == "[REDACTED:email] and [REDACTED:email]"
    assert counts["email"] == 2
