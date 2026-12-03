import pytest

from app.agents.llm import FakeLLM
from app.contracts import Stage
from app.pipeline import Outcome, Pipeline
from app.routing import ModelRouter, Task, Tier
from tests import fixtures


def make_router(**kwargs):
    return ModelRouter(FakeLLM("fake-light"), FakeLLM("fake-reasoning"), **kwargs)


@pytest.mark.parametrize(
    ("task", "tier"),
    [
        (Task.MATCH, Tier.TIER_0),
        (Task.REDACT, Tier.TIER_0),
        (Task.ROUTE_OWNERSHIP, Tier.TIER_1),
        (Task.ROOT_CAUSE, Tier.TIER_2),
        (Task.DRAFT, Tier.TIER_2),
    ],
)
def test_task_to_tier_mapping(task, tier):
    assert make_router().spec_for(task).tier is tier


def test_tier_zero_has_no_model_and_no_price():
    spec = make_router().spec_for(Task.MATCH)
    assert spec.llm is None and spec.cost(10_000) == 0.0


def test_tier_one_uses_light_model_and_tier_two_the_reasoning_model():
    router = make_router()
    assert router.spec_for(Task.ROUTE_OWNERSHIP).llm is router.light
    assert router.spec_for(Task.DRAFT).llm is router.reasoning
    assert router.spec_for(Task.ROUTE_OWNERSHIP).price_per_1k < router.spec_for(Task.DRAFT).price_per_1k


def test_prices_can_be_overridden():
    router = make_router(prices={Tier.TIER_2: 0.03})
    assert router.spec_for(Task.DRAFT).price_per_1k == 0.03
    assert router.naive_cost(1000) == pytest.approx(0.03)


def test_clean_invoice_makes_zero_llm_calls_and_costs_nothing():
    light, reasoning = FakeLLM("l"), FakeLLM("r")
    result = Pipeline(ModelRouter(light, reasoning)).process(fixtures.clean())
    assert result.outcome is Outcome.AUTO_APPROVED
    assert result.ticket is None
    assert light.calls == [] and reasoning.calls == []
    assert sum(log.estimated_cost_usd for log in result.telemetry) == 0.0
    assert sum(log.tokens_used for log in result.telemetry) == 0


def test_clean_invoice_reports_the_cost_a_naive_all_llm_run_would_have_paid():
    result = Pipeline(make_router()).process(fixtures.clean())
    gate = next(log for log in result.telemetry if log.stage is Stage.MATCH_GATE)
    assert gate.naive_all_llm_cost_usd > 0


def test_exception_uses_both_tiers_and_is_cheaper_than_all_reasoning():
    light, reasoning = FakeLLM("l"), FakeLLM("r")
    ticket = Pipeline(ModelRouter(light, reasoning)).process(fixtures.partial_delivery()).ticket
    assert len(light.calls) == 1  # ownership rationale
    assert len(reasoning.calls) == 2  # root cause + draft
    t = ticket.telemetry
    assert 0 < t.estimated_cost_usd < t.naive_all_llm_cost_usd
    assert t.tokens_used > 0
    assert t.model_used == "tiered(l/r)"


def test_ticket_cost_equals_the_sum_of_stage_costs():
    result = Pipeline(make_router()).process(fixtures.price_variance())
    assert result.ticket.telemetry.estimated_cost_usd == pytest.approx(
        sum(log.estimated_cost_usd for log in result.telemetry), abs=1e-6
    )
    assert {log.ticket_id for log in result.telemetry} == {result.ticket.ticket_id}


def test_mixed_batch_blended_cost_is_well_below_naive():
    pipeline = Pipeline(make_router())
    batch = [fixtures.clean()] * 7 + [fixtures.partial_delivery(), fixtures.price_variance(), fixtures.missing_grn()]
    tiered = naive = 0.0
    for triplet in batch:
        result = pipeline.process(triplet)
        tiered += sum(log.estimated_cost_usd for log in result.telemetry)
        naive += (
            result.ticket.telemetry.naive_all_llm_cost_usd
            if result.ticket
            else sum(log.naive_all_llm_cost_usd for log in result.telemetry)
        )
    assert naive > 0
    assert tiered <= naive * 0.35  # at least 65% cheaper with a 70% clean mix
