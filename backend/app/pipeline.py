"""End-to-end pipeline: redact -> deterministic gate -> (exceptions only) agent swarm.

Prateek wires `Pipeline.process` into POST /ingest (Task 11).
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Collection
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum

from app.agents.llm import count_tokens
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


@dataclass
class PipelineResult:
    outcome: Outcome
    match: MatchResult
    ticket: ExceptionTicket | None = None
    telemetry: list[TelemetryLog] = field(default_factory=list)


def _stage_log(stage: Stage, started: float, **extra) -> TelemetryLog:
    return TelemetryLog(
        log_id=f"TEL-{uuid.uuid4().hex[:10]}",
        stage=stage,
        latency_ms=int((time.perf_counter() - started) * 1000),
        created_at=datetime.now(UTC),
        **extra,
    )


class Pipeline:
    def __init__(self, router: ModelRouter, price_tolerance_pct: float = DEFAULT_PRICE_TOLERANCE_PCT) -> None:
        self.router = router
        self.price_tolerance_pct = price_tolerance_pct
        self._swarm = build_swarm(router)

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

        tokens = sum(log.tokens_used for log in swarm_logs)
        cost = round(sum(log.estimated_cost_usd for log in swarm_logs), 6)
        latency = redaction_log.latency_ms + gate_log.latency_ms + sum(log.latency_ms for log in swarm_logs)
        ticket = ExceptionTicket(
            ticket_id=ticket_id or f"EXC-{triplet.invoice.invoice_id}",
            invoice_id=triplet.invoice.invoice_id,
            po_id=triplet.po.po_id,
            grn_id=triplet.grn.grn_id if triplet.grn else None,
            vendor_name=triplet.invoice.vendor_name,
            status=TicketStatus.OPEN,
            routing_path=RoutingPath.TIER_2_MULTI_AGENT,
            exception_type=match.exception_type,
            assigned_department=state["department"],
            sla_hours_remaining=state["sla_hours"],
            confidence_score=state["confidence_score"],
            pii_redacted_fields=redaction.redacted_fields,
            root_cause_summary=state["root_cause_summary"],
            line_item_diffs=match.line_diffs,
            recommended_action=state["recommended_action"],
            drafted_communication=state["drafted_communication"],
            telemetry=Telemetry(
                latency_ms=latency,
                tokens_used=tokens,
                estimated_cost_usd=cost,
                naive_all_llm_cost_usd=round(self.router.naive_cost(tokens), 6),
                model_used=self.router.model_label,
            ),
        )
        logs = [redaction_log, gate_log, *swarm_logs]
        logs = [log.model_copy(update={"ticket_id": ticket.ticket_id}) for log in logs]
        return PipelineResult(Outcome.EXCEPTION, match, ticket, logs)
