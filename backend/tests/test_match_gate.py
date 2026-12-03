import pytest

from app.contracts import ExceptionType, InvoiceLine, Scenario
from app.matching.gate import evaluate
from tests import fixtures
from tests.fixtures import make_triplet


def test_clean_triplet_is_auto_approved_with_no_diffs():
    result = evaluate(fixtures.clean())
    assert result.is_clean
    assert result.exception_type is None
    assert result.line_diffs == []


def test_partial_delivery_overbill_matches_contract_example():
    result = evaluate(fixtures.partial_delivery())
    assert not result.is_clean
    assert result.exception_type is ExceptionType.PARTIAL_DELIVERY_OVERBILL
    (diff,) = result.line_diffs
    assert (diff.po_qty, diff.grn_qty, diff.invoice_qty) == (100, 75, 100)
    assert diff.variance_amount == 1250.0
    assert result.total_variance == 1250.0


def test_price_variance_beyond_tolerance():
    result = evaluate(fixtures.price_variance())
    assert result.exception_type is ExceptionType.PRICE_VARIANCE
    (diff,) = result.line_diffs
    assert diff.po_unit_price == 50.0 and diff.unit_price == 55.0
    assert diff.variance_amount == 500.0  # 5.00 * 100 units


def test_missing_grn():
    result = evaluate(fixtures.missing_grn())
    assert result.exception_type is ExceptionType.MISSING_GRN
    assert result.line_diffs[0].grn_qty is None
    assert result.total_variance == 5000.0


def test_duplicate_invoice_id():
    result = evaluate(fixtures.duplicate(), seen_invoice_ids={"INV-8841"})
    assert result.exception_type is ExceptionType.DUPLICATE_INVOICE
    assert "INV-8841" in result.evidence[0]


def test_duplicate_wins_over_other_problems():
    triplet = make_triplet(grn_qty=None)
    result = evaluate(triplet, seen_invoice_ids={"INV-8841"})
    assert result.exception_type is ExceptionType.DUPLICATE_INVOICE


@pytest.mark.parametrize(
    ("inv_price", "expected_clean"),
    [(50.0, True), (50.99, True), (51.0, True), (51.01, False), (48.99, False), (49.0, True)],
)
def test_price_tolerance_boundary_is_two_percent_by_default(inv_price, expected_clean):
    assert evaluate(make_triplet(inv_price=inv_price)).is_clean is expected_clean


def test_price_tolerance_is_configurable():
    triplet = make_triplet(inv_price=55.0)
    assert evaluate(triplet, price_tolerance_pct=10.0).is_clean
    assert not evaluate(triplet, price_tolerance_pct=0.0).is_clean


def test_quantity_has_zero_tolerance():
    assert not evaluate(make_triplet(inv_qty=101, po_qty=101, grn_qty=100)).is_clean


def test_invoice_above_po_is_flagged_even_if_fully_received():
    result = evaluate(make_triplet(po_qty=100, grn_qty=120, inv_qty=120))
    assert result.exception_type is ExceptionType.PARTIAL_DELIVERY_OVERBILL
    assert result.line_diffs[0].variance_amount == 1000.0  # 20 units over PO * 50


def test_underbilling_received_goods_is_clean():
    assert evaluate(make_triplet(grn_qty=100, inv_qty=90)).is_clean


def test_item_not_on_po():
    extra = InvoiceLine(item_code="ZZ-9", description="Mystery part", qty=2, unit_price=10.0)
    result = evaluate(make_triplet(extra_invoice_lines=[extra]))
    assert result.exception_type is ExceptionType.UNORDERED_ITEM
    assert result.line_diffs[0].item_code == "ZZ-9"
    assert result.line_diffs[0].variance_amount == 20.0


def test_quantity_problem_takes_priority_over_price_problem():
    result = evaluate(make_triplet(grn_qty=75, inv_price=60.0))
    assert result.exception_type is ExceptionType.PARTIAL_DELIVERY_OVERBILL
    # 25 unreceived units at 60 plus 10 price delta on 75 received units
    assert result.line_diffs[0].variance_amount == 25 * 60.0 + 10.0 * 75


def test_gate_never_calls_an_llm(monkeypatch):
    import socket

    def blocked(*_a, **_k):
        raise AssertionError("network access is not allowed in the deterministic gate")

    monkeypatch.setattr(socket, "socket", blocked)
    assert evaluate(fixtures.partial_delivery()).exception_type is ExceptionType.PARTIAL_DELIVERY_OVERBILL


@pytest.mark.parametrize(
    ("triplet", "seen", "expected"),
    [
        (fixtures.clean(), set(), None),
        (fixtures.partial_delivery(), set(), ExceptionType.PARTIAL_DELIVERY_OVERBILL),
        (fixtures.price_variance(), set(), ExceptionType.PRICE_VARIANCE),
        (fixtures.missing_grn(), set(), ExceptionType.MISSING_GRN),
        (fixtures.duplicate(), {"INV-8841"}, ExceptionType.DUPLICATE_INVOICE),
    ],
)
def test_every_scenario_classifies_as_labelled(triplet, seen, expected):
    assert triplet.scenario in set(Scenario)
    assert evaluate(triplet, seen_invoice_ids=seen).exception_type is expected
