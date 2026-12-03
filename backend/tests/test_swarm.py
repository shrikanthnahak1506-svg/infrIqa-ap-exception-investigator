import json

import pytest

from app.agents.llm import FakeLLM
from app.contracts import Department, ExceptionTicket, ExceptionType, Stage
from app.pipeline import Outcome, Pipeline
from app.routing import ModelRouter
from tests import fixtures


def make_pipeline(light=None, reasoning=None):
    light = light or FakeLLM("fake-light")
    reasoning = reasoning or FakeLLM("fake-reasoning")
    return Pipeline(ModelRouter(light, reasoning)), light, reasoning


CASES = [
    (fixtures.partial_delivery, set(), ExceptionType.PARTIAL_DELIVERY_OVERBILL, Department.WAREHOUSE, 24),
    (fixtures.price_variance, set(), ExceptionType.PRICE_VARIANCE, Department.PROCUREMENT, 48),
    (fixtures.missing_grn, set(), ExceptionType.MISSING_GRN, Department.WAREHOUSE, 24),
    (fixtures.duplicate, {"INV-8841"}, ExceptionType.DUPLICATE_INVOICE, Department.FINANCE, 12),
]


@pytest.mark.parametrize(("build", "seen", "kind", "department", "sla"), CASES)
def test_exception_becomes_full_valid_ticket(build, seen, kind, department, sla):
    pipeline, _, _ = make_pipeline()
    result = pipeline.process(build(), seen_invoice_ids=seen)

    assert result.outcome is Outcome.EXCEPTION
    ticket = result.ticket
    assert ticket.exception_type is kind
    assert ticket.assigned_department is department
    assert ticket.sla_hours_remaining == sla
    assert ticket.invoice_id in ticket.root_cause_summary
    assert ticket.invoice_id in ticket.drafted_communication
    assert ticket.drafted_communication.startswith("Subject:")
    assert 0.0 <= ticket.confidence_score <= 1.0
    # round trip through the shared contract
    assert ExceptionTicket.model_validate_json(ticket.model_dump_json()) == ticket


def test_partial_delivery_ticket_matches_the_contract_example():
    ticket = make_pipeline()[0].process(fixtures.partial_delivery()).ticket
    assert ticket.confidence_score == 0.96
    assert "GRN-9920" in ticket.root_cause_summary and "MTR-X2" in ticket.root_cause_summary
    assert ticket.line_item_diffs[0].variance_amount == 1250.0
    assert ticket.recommended_action == "Hold $1,250.00 payment; issue credit memo request referencing GRN-9920."
    assert ticket.pii_redacted_fields == ["vendor_bank_iban", "contact_phone", "tax_id"]


def test_every_ticket_carries_evidence_for_line_item_exceptions():
    for build, seen, *_ in CASES:
        ticket = make_pipeline()[0].process(build(), seen_invoice_ids=seen).ticket
        if ticket.exception_type is not ExceptionType.DUPLICATE_INVOICE:
            assert ticket.line_item_diffs


def test_no_raw_pii_ever_reaches_an_llm():
    pipeline, light, reasoning = make_pipeline()
    for build, seen, *_ in CASES:
        pipeline.process(build(), seen_invoice_ids=seen)
    sent = "\n".join(system + prompt for llm in (light, reasoning) for system, prompt in llm.calls)
    assert sent  # the LLMs were actually used
    for secret in (fixtures.IBAN, fixtures.PHONE, fixtures.TAX_ID):
        assert secret not in sent


def test_llm_answer_without_evidence_is_rejected_and_replaced():
    def vague(task, facts):
        if task == "root_cause":
            return json.dumps({"root_cause_summary": "Something looks off.", "confidence_score": 0.99})
        return FakeLLM._default(task, facts)

    pipeline, _, _ = make_pipeline(reasoning=FakeLLM("fake-reasoning", responder=vague))
    result = pipeline.process(fixtures.partial_delivery())
    ticket = result.ticket
    assert "INV-8841" in ticket.root_cause_summary and "MTR-X2" in ticket.root_cause_summary
    assert ticket.confidence_score <= 0.5
    investigator = next(log for log in result.telemetry if log.stage is Stage.INVESTIGATOR)
    assert investigator.fallback_triggered


@pytest.mark.parametrize(
    "bad", ["not json at all", "{}", json.dumps({"root_cause_summary": "INV-8841 MTR-X2", "confidence_score": 7})]
)
def test_malformed_or_out_of_range_llm_output_falls_back(bad):
    def broken(task, facts):
        return bad if task == "root_cause" else FakeLLM._default(task, facts)

    pipeline, _, _ = make_pipeline(reasoning=FakeLLM("fake-reasoning", responder=broken))
    result = pipeline.process(fixtures.partial_delivery())
    assert result.ticket.confidence_score <= 0.5
    assert next(log for log in result.telemetry if log.stage is Stage.INVESTIGATOR).fallback_triggered


@pytest.mark.parametrize(("build", "seen", "kind", "department", "sla"), CASES)
def test_good_llm_answer_is_used_as_is_without_fallback(build, seen, kind, department, sla):
    result = make_pipeline()[0].process(build(), seen_invoice_ids=seen)
    assert not any(log.fallback_triggered for log in result.telemetry)
    assert result.ticket.confidence_score > 0.5


def test_pii_hallucinated_in_the_draft_is_masked():
    def leaky(task, facts):
        text = FakeLLM._default(task, facts)
        return text + "\nPay to DE89370400440532013000" if task == "draft" else text

    pipeline, _, _ = make_pipeline(reasoning=FakeLLM("fake-reasoning", responder=leaky))
    draft = pipeline.process(fixtures.partial_delivery()).ticket.drafted_communication
    assert fixtures.IBAN not in draft
    assert "[REDACTED:iban]" in draft


def test_draft_without_subject_line_falls_back_to_template():
    def rambling(task, facts):
        return "Hi there" if task == "draft" else FakeLLM._default(task, facts)

    pipeline, _, _ = make_pipeline(reasoning=FakeLLM("fake-reasoning", responder=rambling))
    result = pipeline.process(fixtures.partial_delivery())
    assert result.ticket.drafted_communication.startswith("Subject: Quantity Discrepancy on INV-8841")
    assert next(log for log in result.telemetry if log.stage is Stage.DRAFTER).fallback_triggered


def test_the_model_cannot_override_the_department():
    def lying(task, facts):
        return "Finance owns this." if task == "route_rationale" else FakeLLM._default(task, facts)

    pipeline, _, _ = make_pipeline(light=FakeLLM("fake-light", responder=lying))
    ticket = pipeline.process(fixtures.partial_delivery()).ticket
    assert ticket.assigned_department is Department.WAREHOUSE


def test_vendor_note_for_disputes_and_internal_brief_for_missing_grn():
    dispute = make_pipeline()[0].process(fixtures.partial_delivery()).ticket.drafted_communication
    brief = make_pipeline()[0].process(fixtures.missing_grn()).ticket.drafted_communication
    assert "Dear Apex Industrial Supplies team," in dispute
    assert "Hello," in brief
