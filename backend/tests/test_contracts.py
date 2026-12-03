import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.contracts import (
    Department,
    DocumentTriplet,
    ExceptionTicket,
    ExceptionType,
    TelemetryLog,
)
from tests import fixtures

SAMPLE = json.loads((Path(__file__).parent / "sample_exception_ticket.json").read_text(encoding="utf-8"))


def test_sample_ticket_from_docs_validates():
    ticket = ExceptionTicket.model_validate(SAMPLE)
    assert ticket.exception_type is ExceptionType.PARTIAL_DELIVERY_OVERBILL
    assert ticket.assigned_department is Department.WAREHOUSE
    assert ticket.line_item_diffs[0].variance_amount == 1250.0


def test_ticket_round_trips_through_json():
    ticket = ExceptionTicket.model_validate(SAMPLE)
    again = ExceptionTicket.model_validate_json(ticket.model_dump_json())
    assert again == ticket


def test_quantity_exception_without_evidence_is_rejected():
    data = {**SAMPLE, "line_item_diffs": []}
    with pytest.raises(ValidationError, match="require line_item_diffs"):
        ExceptionTicket.model_validate(data)


def test_missing_grn_ticket_may_have_no_grn_id():
    data = {**SAMPLE, "exception_type": "MISSING_GRN", "grn_id": None, "line_item_diffs": []}
    assert ExceptionTicket.model_validate(data).grn_id is None


def test_unknown_fields_are_rejected():
    with pytest.raises(ValidationError):
        ExceptionTicket.model_validate({**SAMPLE, "surprise": 1})


def test_confidence_must_be_between_zero_and_one():
    with pytest.raises(ValidationError):
        ExceptionTicket.model_validate({**SAMPLE, "confidence_score": 1.2})


def test_document_triplet_allows_missing_grn():
    triplet = fixtures.missing_grn()
    assert DocumentTriplet.model_validate_json(triplet.model_dump_json()).grn is None


def test_telemetry_log_defaults():
    log = TelemetryLog(log_id="TEL-1", stage="match_gate", latency_ms=1, created_at="2026-12-04T10:15:00Z")
    assert log.tokens_used == 0 and log.estimated_cost_usd == 0.0 and not log.fallback_triggered
