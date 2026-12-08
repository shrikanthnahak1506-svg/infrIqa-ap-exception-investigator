"""Failure-injection tests for the fallback and retry engine (Task 16)."""

import json

import pytest

from app.agents.llm import FakeLLM
from app.agents.resilience import RetryPolicy, TransientLLMError, call_with_fallback
from app.contracts import ExceptionTicket, Stage, TicketStatus
from app.pipeline import LOW_CONFIDENCE_THRESHOLD, Outcome, Pipeline
from app.routing import ModelRouter, Task
from tests import fixtures


class FlakyLLM:
    """Raises `error` for the first `failures` calls, then answers like FakeLLM."""

    def __init__(self, name, failures, error=None):
        self.name = name
        self.failures = failures
        self.error = error or TransientLLMError("429 rate limited")
        self.calls = 0
        self._inner = FakeLLM(name)

    def complete(self, system, prompt):
        self.calls += 1
        if self.calls <= self.failures:
            raise self.error
        return self._inner.complete(system, prompt)


def dead(name, error=None):
    return FlakyLLM(name, failures=10**9, error=error or TransientLLMError("503 unavailable"))


class Clock:
    def __init__(self):
        self.waits = []

    def __call__(self, seconds):
        self.waits.append(seconds)


POLICY = RetryPolicy(max_attempts=3, base_delay_s=0.5, max_delay_s=8.0)


def make(light, reasoning, policy=POLICY):
    clock = Clock()
    return Pipeline(ModelRouter(light, reasoning), retry_policy=policy, sleep=clock), clock


def stage_log(result, stage):
    return next(log for log in result.telemetry if log.stage is stage)


# ---------------------------------------------------------------- policy and chain


def test_backoff_is_exponential_and_capped():
    policy = RetryPolicy(base_delay_s=0.5, max_delay_s=3.0)
    assert [policy.delay(n) for n in (1, 2, 3, 4, 5)] == [0.5, 1.0, 2.0, 3.0, 3.0]


def test_reasoning_tasks_fall_back_to_the_light_model_and_light_tasks_do_not():
    router = ModelRouter(FakeLLM("l"), FakeLLM("r"))
    assert [s.llm.name for s in router.chain_for(Task.ROOT_CAUSE)] == ["r", "l"]
    assert [s.llm.name for s in router.chain_for(Task.DRAFT)] == ["r", "l"]
    assert [s.llm.name for s in router.chain_for(Task.ROUTE_OWNERSHIP)] == ["l"]
    assert router.chain_for(Task.MATCH) == []


ROUTE_PROMPT = 'TASK: route_rationale\nFACTS: {"exception_type": "X", "invoice_id": "INV-1", "department": "Finance"}'


def reasoning_chain(reasoning, light=None):
    return ModelRouter(light or FakeLLM("l"), reasoning).chain_for(Task.ROOT_CAUSE)


def test_transient_error_is_retried_then_succeeds():
    clock = Clock()
    outcome = call_with_fallback(reasoning_chain(FlakyLLM("r", failures=2)), "sys", ROUTE_PROMPT, POLICY, clock)
    assert outcome.response is not None
    assert outcome.model == "r"
    assert (outcome.attempts, outcome.retried, outcome.switched) == (3, True, False)
    assert clock.waits == [0.5, 1.0]
    assert len(outcome.errors) == 2


@pytest.mark.parametrize("error", [TimeoutError("read timed out"), ConnectionError("reset by peer")])
def test_timeouts_and_dropped_connections_count_as_transient(error):
    clock = Clock()
    chain = reasoning_chain(FlakyLLM("r", failures=1, error=error))
    outcome = call_with_fallback(chain, "sys", ROUTE_PROMPT, POLICY, clock)
    assert outcome.model == "r" and outcome.retried
    assert clock.waits == [0.5]


def test_non_transient_error_skips_retries_and_switches_model():
    reasoning = dead("r", error=ValueError("400 bad request"))
    clock = Clock()
    outcome = call_with_fallback(reasoning_chain(reasoning), "sys", ROUTE_PROMPT, POLICY, clock)
    assert reasoning.calls == 1
    assert clock.waits == []
    assert outcome.model == "l" and outcome.switched


def test_all_models_failing_returns_no_response_instead_of_raising():
    clock = Clock()
    outcome = call_with_fallback(ModelRouter(dead("l"), dead("r")).chain_for(Task.ROOT_CAUSE), "s", "p", POLICY, clock)
    assert outcome.response is None
    assert outcome.model == "deterministic"
    assert outcome.attempts == 6
    assert outcome.cost == 0.0 and outcome.tokens == 0
    assert len(clock.waits) == 4  # two retries per model, no wait after the last try


# ---------------------------------------------------------------- pipeline under failure


def test_rate_limited_reasoning_model_recovers_after_retries():
    reasoning = FlakyLLM("r", failures=2)
    pipeline, clock = make(FakeLLM("l"), reasoning)
    result = pipeline.process(fixtures.partial_delivery())

    ticket = result.ticket
    assert ticket.status is TicketStatus.OPEN
    assert ticket.confidence_score == 0.96
    investigator = stage_log(result, Stage.INVESTIGATOR)
    assert investigator.fallback_triggered and investigator.model_used == "r"
    assert clock.waits[:2] == [0.5, 1.0]
    assert any("429" in d for d in result.diagnostics)


def test_reasoning_outage_switches_to_the_light_model_and_prices_it_as_light():
    pipeline, _ = make(FakeLLM("l"), dead("r"))
    result = pipeline.process(fixtures.price_variance())

    for stage in (Stage.INVESTIGATOR, Stage.DRAFTER):
        log = stage_log(result, stage)
        assert log.model_used == "l" and log.fallback_triggered
    router = pipeline.router
    investigator = stage_log(result, Stage.INVESTIGATOR)
    assert investigator.estimated_cost_usd == pytest.approx(
        router.chain_for(Task.ROUTE_OWNERSHIP)[0].cost(investigator.tokens_used), abs=1e-6
    )
    assert "INV-8841" in result.ticket.root_cause_summary
    assert any("answered by fallback model l" in d for d in result.diagnostics)


def test_total_outage_still_produces_a_valid_escalated_ticket():
    pipeline, _ = make(dead("l"), dead("r"))
    result = pipeline.process(fixtures.partial_delivery())

    assert result.outcome is Outcome.EXCEPTION
    ticket = result.ticket
    ExceptionTicket.model_validate_json(ticket.model_dump_json())
    assert ticket.status is TicketStatus.ESCALATED
    assert ticket.confidence_score <= 0.5 < LOW_CONFIDENCE_THRESHOLD
    assert "INV-8841" in ticket.root_cause_summary and "MTR-X2" in ticket.root_cause_summary
    assert ticket.drafted_communication.startswith("Subject: Quantity Discrepancy on INV-8841")
    assert ticket.recommended_action.startswith("Hold $1,250.00")
    assert ticket.telemetry.estimated_cost_usd == 0.0
    for stage in (Stage.INVESTIGATOR, Stage.ROUTER, Stage.DRAFTER):
        log = stage_log(result, stage)
        assert log.fallback_triggered and log.model_used == "deterministic"
    assert any("all models failed" in d for d in result.diagnostics)
    assert any("escalated for human review" in d for d in result.diagnostics)


def test_department_is_unchanged_by_an_outage():
    healthy = make(FakeLLM("l"), FakeLLM("r"))[0].process(fixtures.missing_grn()).ticket
    broken = make(dead("l"), dead("r"))[0].process(fixtures.missing_grn()).ticket
    assert broken.assigned_department is healthy.assigned_department
    assert broken.sla_hours_remaining == healthy.sla_hours_remaining


def test_rejected_model_answer_is_explained_in_diagnostics():
    def vague(task, facts):
        if task == "root_cause":
            return json.dumps({"root_cause_summary": "Looks wrong.", "confidence_score": 0.99})
        return FakeLLM._default(task, facts)

    pipeline, _ = make(FakeLLM("l"), FakeLLM("r", responder=vague))
    result = pipeline.process(fixtures.partial_delivery())
    assert result.ticket.status is TicketStatus.ESCALATED
    assert any("rejected model answer" in d for d in result.diagnostics)


def test_healthy_run_has_no_fallbacks_no_waits_and_no_diagnostics():
    pipeline, clock = make(FakeLLM("l"), FakeLLM("r"))
    result = pipeline.process(fixtures.partial_delivery())
    assert not any(log.fallback_triggered for log in result.telemetry)
    assert clock.waits == []
    assert result.diagnostics == []
    assert result.ticket.status is TicketStatus.OPEN


# ---------------------------------------------------------------- malformed documents


def test_valid_raw_payload_is_processed():
    pipeline, _ = make(FakeLLM("l"), FakeLLM("r"))
    result = pipeline.process_payload(fixtures.partial_delivery().model_dump_json())
    assert result.outcome is Outcome.EXCEPTION
    assert result.ticket.line_item_diffs[0].variance_amount == 1250.0


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ("{not json", "document"),
        ({"triplet_id": "T1"}, "invoice"),
        ("bad-quantity", "invoice.lines.0.qty"),
        ("no-lines", "invoice.lines"),
        ("unexpected-field", "invoice.surprise"),
    ],
)
def test_malformed_documents_need_review_and_never_reach_a_model(payload, expected):
    good = fixtures.partial_delivery().model_dump(mode="json")
    if payload == "bad-quantity":
        good["invoice"]["lines"][0]["qty"] = -5
        payload = good
    elif payload == "no-lines":
        good["invoice"]["lines"] = []
        payload = good
    elif payload == "unexpected-field":
        good["invoice"]["surprise"] = 1
        payload = good

    light, reasoning = FakeLLM("l"), FakeLLM("r")
    pipeline, _ = make(light, reasoning)
    result = pipeline.process_payload(payload)

    assert result.outcome is Outcome.NEEDS_REVIEW
    assert result.ticket is None and result.match is None
    assert light.calls == [] and reasoning.calls == []
    assert any(expected in d for d in result.diagnostics), result.diagnostics
    (log,) = result.telemetry
    assert log.stage is Stage.FALLBACK and log.fallback_triggered


def test_raw_pii_is_not_echoed_in_validation_diagnostics():
    good = fixtures.partial_delivery().model_dump(mode="json")
    good["invoice"]["lines"] = []
    result = make(FakeLLM("l"), FakeLLM("r"))[0].process_payload(good)
    joined = "\n".join(result.diagnostics)
    for secret in (fixtures.IBAN, fixtures.PHONE, fixtures.TAX_ID):
        assert secret not in joined
