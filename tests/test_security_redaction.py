"""Security & resilience invariants for InfrIQa (Task #21 — Anshuman).

Runs in CI with zero network and zero credentials, matching QA-PLAN.md's
"fake deterministic LLM" rule. Establishes contract-level invariants that
the backend MUST satisfy once it lands.
"""
from __future__ import annotations
import re

import pytest

from benchmark.core import build_corpus, MockAdapter, SCENARIOS

# 20-char synthetic IBAN; purely for testing the redaction assertion,
# never a real account.
FAKE_IBAN = "GB00TESTSYNTHETIC00000000"
FAKE_ACCT = "4242424242424242"
FAKE_PHONE = "+44 7700 900123"
FAKE_TAX = "TESTSYNTH-1234567"


def _deep_strings(obj) -> list[str]:
    out: list[str] = []
    if isinstance(obj, dict):
        for v in obj.values():
            out.extend(_deep_strings(v))
    elif isinstance(obj, list):
        for v in obj:
            out.extend(_deep_strings(v))
    elif isinstance(obj, str):
        out.append(obj)
    return out


def _mock_ticket_with_pii():
    triplet = build_corpus(1, seed=1)[0]
    # Inject PII into fields a real parser might surface — the mock adapter
    # must not forward them into its ticket.
    triplet["invoice"]["vendor_bank_iban"] = FAKE_IBAN
    triplet["invoice"]["contact_phone"] = FAKE_PHONE
    triplet["invoice"]["tax_id"] = FAKE_TAX
    triplet["invoice"]["lines"][0]["account_number"] = FAKE_ACCT
    return MockAdapter("tiered").investigate(triplet)


def test_pii_fields_declared_redacted():
    ticket = _mock_ticket_with_pii()
    assert "vendor_bank_iban" in ticket["pii_redacted_fields"]
    assert "contact_phone" in ticket["pii_redacted_fields"]


def test_no_raw_iban_in_ticket():
    ticket = _mock_ticket_with_pii()
    for s in _deep_strings(ticket):
        assert FAKE_IBAN not in s, "raw IBAN leaked into ticket"


def test_no_raw_account_number_in_ticket():
    ticket = _mock_ticket_with_pii()
    for s in _deep_strings(ticket):
        assert FAKE_ACCT not in s, "raw account number leaked into ticket"


def test_no_raw_phone_in_ticket():
    ticket = _mock_ticket_with_pii()
    for s in _deep_strings(ticket):
        assert FAKE_PHONE not in s, "raw phone leaked into ticket"


def test_no_raw_tax_id_in_ticket():
    ticket = _mock_ticket_with_pii()
    for s in _deep_strings(ticket):
        assert FAKE_TAX not in s, "raw tax ID leaked into ticket"


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_contract_line_item_diffs_rule(scenario: str):
    """docs/contracts.md: 'A ticket without evidence is rejected.'"""
    triplet = next(t for t in build_corpus(50, seed=2) if t["scenario"] == scenario)
    ticket = MockAdapter("tiered").investigate(triplet)
    if scenario == "CLEAN":
        # clean path is auto-approved and allowed to have empty diffs
        return
    assert ticket["line_item_diffs"], (
        f"{scenario}: ticket missing line_item_diffs (contract rule)"
    )


def test_clean_scenario_zero_cost_in_tiered():
    triplet = next(t for t in build_corpus(20, seed=3) if t["scenario"] == "CLEAN")
    ticket = MockAdapter("tiered").investigate(triplet)
    tel = ticket["telemetry"]
    assert ticket["routing_path"] == "TIER_0_DETERMINISTIC"
    assert tel["estimated_cost_usd"] == 0.0
    assert tel["tokens_used"] == 0


def test_ticket_routing_path_enum():
    """Contract enum: TIER_0_DETERMINISTIC | TIER_2_MULTI_AGENT."""
    triplet = build_corpus(1, seed=4)[0]
    for mode in ("naive", "tiered"):
        ticket = MockAdapter(mode).investigate(triplet)
        assert ticket["routing_path"] in {
            "TIER_0_DETERMINISTIC", "TIER_2_MULTI_AGENT",
        }