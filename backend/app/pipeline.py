"""End-to-end pipeline: validate -> redact -> deterministic gate -> (exceptions only) agent swarm.

Prateek wires `Pipeline.process_payload` (raw JSON) or `Pipeline.process` (validated
triplet) into POST /ingest (Task 11). Neither raises on bad input or provider outages.
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Callable, Collection
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any

from pydantic import ValidationError

from app.agents.llm import count_tokens
from app.agents.resilience import RetryPolicy
from app.agents.swarm import build_swarm
from app.contracts import (
    DocumentTriplet,
    ExceptionTicket,
    RoutingPath,
    Stage,
    Telemetry,
    TelemetryLog,
    TicketStatus,
)
from app.guardrails.redaction import redact_triplet
from app.matching.gate import DEFAULT_PRICE_TOLERANCE_PCT, MatchResult, evaluate
from app.routing import NAIVE_OUTPUT_TOKENS, ModelRouter


class Outcome(str, Enum):
    AUTO_APPROVED = "AUTO_APPROVED"
    EXCEPTION = "EXCEPTION"
    NEEDS_REVIEW = "NEEDS_REVIEW"  # input could not be parsed; nothing was matched


# Tickets below this confidence go to a human instead of the normal queue.
LOW_CONFIDENCE_THRESHOLD = 0.6


@dataclass
class PipelineResult:
    outcome: Outcome
    match: MatchResult | None
    ticket: ExceptionTicket | None = None
    telemetry: list[TelemetryLog] = field(default_factory=list)
    diagnostics: list[str] = field(default_factory=list)


def _validation_reasons(exc: ValidationError) -> list[str]:
    reasons = []
    for err in exc.errors():
        where = ".".join(str(part) for part in err["loc"]) or "document"
        reasons.append(f"invalid document: {where}: {err['msg']}")
    return reasons


def _stage_log(stage: Stage, started: float, **extra) -> TelemetryLog:
    return TelemetryLog(
        log_id=f"TEL-{uuid.uuid4().hex[:10]}",
        stage=stage,
        latency_ms=int((time.perf_counter() - started) * 1000),
        created_at=datetime.now(UTC),
        **extra,
    )


class Pipeline:
    def __init__(
        self,
        router: ModelRouter,
        price_tolerance_pct: float = DEFAULT_PRICE_TOLERANCE_PCT,
        retry_policy: RetryPolicy | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.router = router
        self.price_tolerance_pct = price_tolerance_pct
        self._swarm = build_swarm(router, retry_policy, sleep)

    def process_payload(
        self,
        payload: dict[str, Any] | str | bytes,
        seen_invoice_ids: Collection[str] = frozenset(),
        ticket_id: str | None = None,
    ) -> PipelineResult:
        """Validate raw input first. Malformed documents come back as NEEDS_REVIEW with
        readable reasons and never reach the gate or any model."""
        started = time.perf_counter()
        try:
            if isinstance(payload, dict):
                triplet = DocumentTriplet.model_validate(payload)
            else:
                triplet = DocumentTriplet.model_validate_json(payload)
        except ValidationError as exc:
            log = _stage_log(Stage.FALLBACK, started, model_used="tier0-rules", fallback_triggered=True)
            return PipelineResult(Outcome.NEEDS_REVIEW, None, None, [log], _validation_reasons(exc))
        return self.process(triplet, seen_invoice_ids, ticket_id)

    def process(
        self,
        triplet: DocumentTriplet,
        seen_invoice_ids: Collection[str] = frozenset(),
        ticket_id: str | None = None,
    ) -> PipelineResult:
        t0 = time.perf_counter()
        redaction = redact_triplet(triplet)
        redaction_log = _stage_log(Stage.REDACTION, t0, pii_redaction_events=redaction.events, model_used="tier0-rules")

        t1 = time.perf_counter()
        match = evaluate(redaction.triplet, seen_invoice_ids, self.price_tolerance_pct)
        gate_log = _stage_log(Stage.MATCH_GATE, t1, model_used="tier0-rules")

        if match.is_clean:
            naive_tokens = count_tokens(redaction.triplet.model_dump_json()) + NAIVE_OUTPUT_TOKENS
            gate_log = gate_log.model_copy(
                update={"naive_all_llm_cost_usd": round(self.router.naive_cost(naive_tokens), 6)}
            )
            return PipelineResult(Outcome.AUTO_APPROVED, match, None, [redaction_log, gate_log])

        state = self._swarm.invoke(
            {
                "triplet": redaction.triplet,
                "match": match,
                "pii_redacted_fields": redaction.redacted_fields,
                "telemetry": [],
            }
        )
        swarm_logs: list[TelemetryLog] = state["telemetry"]
        diagnostics: list[str] = list(state.get("diagnostics", []))
        confidence = state["confidence_score"]
        status = TicketStatus.OPEN
        if confidence < LOW_CONFIDENCE_THRESHOLD:
            status = TicketStatus.ESCALATED
            diagnostics.append(f"confidence {confidence} below {LOW_CONFIDENCE_THRESHOLD}: escalated for human review")

        tokens = sum(log.tokens_used for log in swarm_logs)
        cost = round(sum(log.estimated_cost_usd for log in swarm_logs), 6)
        naive_cost = round(self.router.naive_cost(tokens), 6)
        latency = redaction_log.latency_ms + gate_log.latency_ms + sum(log.latency_ms for log in swarm_logs)
        # Store the whole hypothetical all-LLM baseline once on the gate event, so
        # persisted stage logs can power /ops-metrics without duplicating the cost.
        gate_log = gate_log.model_copy(update={"naive_all_llm_cost_usd": naive_cost})
        ticket = ExceptionTicket(
            ticket_id=ticket_id or f"EXC-{triplet.invoice.invoice_id}",
            invoice_id=triplet.invoice.invoice_id,
            po_id=triplet.po.po_id,
            grn_id=triplet.grn.grn_id if triplet.grn else None,
            vendor_name=triplet.invoice.vendor_name,
            status=status,
            routing_path=RoutingPath.TIER_2_MULTI_AGENT,
            exception_type=match.exception_type,
            assigned_department=state["department"],
            sla_hours_remaining=state["sla_hours"],
            confidence_score=confidence,
            pii_redacted_fields=redaction.redacted_fields,
            root_cause_summary=state["root_cause_summary"],
            line_item_diffs=match.line_diffs,
            recommended_action=state["recommended_action"],
            drafted_communication=state["drafted_communication"],
            telemetry=Telemetry(
                latency_ms=latency,
                tokens_used=tokens,
                estimated_cost_usd=cost,
                naive_all_llm_cost_usd=naive_cost,
                model_used=self.router.model_label,
            ),
        )
        logs = [redaction_log, gate_log, *swarm_logs]
        logs = [log.model_copy(update={"ticket_id": ticket.ticket_id}) for log in logs]
        return PipelineResult(Outcome.EXCEPTION, match, ticket, logs, diagnostics)
