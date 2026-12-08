"""LangGraph multi-agent swarm (Task 7).

investigator -> router -> drafter, run only for exceptions the match gate flags.
Every LLM answer is validated. Answers that lack evidence are rejected and replaced
with the deterministic evidence-cited wording, with confidence capped.
"""

from __future__ import annotations

import json
import operator
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents import explain
from app.agents.resilience import CallOutcome, RetryPolicy, call_with_fallback
from app.contracts import Department, DocumentTriplet, ExceptionType, Stage, TelemetryLog
from app.guardrails.redaction import redact_text
from app.matching.gate import MatchResult
from app.routing import ModelRouter, Task

PROMPT_VERSION = "v1"
FALLBACK_CONFIDENCE_CAP = 0.5

DEPARTMENT_BY_TYPE: dict[ExceptionType, Department] = {
    ExceptionType.PARTIAL_DELIVERY_OVERBILL: Department.WAREHOUSE,
    ExceptionType.MISSING_GRN: Department.WAREHOUSE,
    ExceptionType.PRICE_VARIANCE: Department.PROCUREMENT,
    ExceptionType.UNORDERED_ITEM: Department.PROCUREMENT,
    ExceptionType.DUPLICATE_INVOICE: Department.FINANCE,
}

SLA_HOURS_BY_TYPE: dict[ExceptionType, int] = {
    ExceptionType.DUPLICATE_INVOICE: 12,
    ExceptionType.PARTIAL_DELIVERY_OVERBILL: 24,
    ExceptionType.MISSING_GRN: 24,
    ExceptionType.PRICE_VARIANCE: 48,
    ExceptionType.UNORDERED_ITEM: 48,
}

_SYSTEMS = {
    "root_cause": (
        f"[{PROMPT_VERSION}] You are an accounts payable root-cause investigator. Use only the facts given. "
        'Reply with JSON: {"root_cause_summary": str, "confidence_score": number 0..1}. '
        "The summary must cite the invoice id and the item codes."
    ),
    "route_rationale": f"[{PROMPT_VERSION}] In one sentence, explain why the given department owns this exception.",
    "draft": (
        f"[{PROMPT_VERSION}] Draft a short, polite email starting with a 'Subject:' line. "
        "Cite the document ids and amounts. Use only the facts given."
    ),
}


class SwarmState(TypedDict, total=False):
    triplet: DocumentTriplet  # already redacted
    match: MatchResult
    pii_redacted_fields: list[str]
    root_cause_summary: str
    confidence_score: float
    department: Department
    sla_hours: int
    routing_rationale: str
    recommended_action: str
    drafted_communication: str
    telemetry: Annotated[list[TelemetryLog], operator.add]
    diagnostics: Annotated[list[str], operator.add]


def build_facts(triplet: DocumentTriplet, match: MatchResult) -> explain.Facts:
    assert match.exception_type is not None
    invoice_total = sum(line.qty * line.unit_price for line in triplet.invoice.lines)
    return {
        "invoice_id": triplet.invoice.invoice_id,
        "po_id": triplet.po.po_id,
        "grn_id": triplet.grn.grn_id if triplet.grn else None,
        "vendor_name": triplet.invoice.vendor_name,
        "exception_type": match.exception_type.value,
        "total_variance": match.total_variance,
        "invoice_total": round(invoice_total, 2),
        "line_item_diffs": [d.model_dump() for d in match.line_diffs],
        "evidence": match.evidence,
    }


def _prompt(task: str, facts: explain.Facts) -> str:
    return f"TASK: {task}\nFACTS: {json.dumps(facts, sort_keys=True)}"


def cites_evidence(text: str, facts: explain.Facts) -> bool:
    """A summary counts as evidence-cited if it names the invoice and, where there are
    line diffs, at least one affected item code."""
    if facts["invoice_id"] not in text:
        return False
    items = [d["item_code"] for d in facts["line_item_diffs"]]
    return not items or any(code in text for code in items)


def _log(stage: Stage, started: float, outcome: CallOutcome, fallback: bool) -> TelemetryLog:
    return TelemetryLog(
        log_id=f"TEL-{uuid.uuid4().hex[:10]}",
        stage=stage,
        latency_ms=int((time.perf_counter() - started) * 1000),
        tokens_used=outcome.tokens,
        estimated_cost_usd=round(outcome.cost, 6),
        model_used=outcome.model,
        fallback_triggered=fallback,
        created_at=datetime.now(UTC),
    )


def _diagnostics(stage: Stage, outcome: CallOutcome, note: str | None = None) -> list[str]:
    out = [f"{stage.value}: {error}" for error in outcome.errors]
    if outcome.switched and outcome.response is not None:
        out.append(f"{stage.value}: answered by fallback model {outcome.model}")
    if outcome.response is None:
        out.append(f"{stage.value}: all models failed, used deterministic text")
    if note:
        out.append(f"{stage.value}: {note}")
    return out


def build_swarm(router: ModelRouter, policy: RetryPolicy | None = None, sleep: Callable[[float], None] = time.sleep):
    policy = policy or RetryPolicy()

    def call(task: Task, system_key: str, facts: explain.Facts) -> CallOutcome:
        return call_with_fallback(
            router.chain_for(task), _SYSTEMS[system_key], _prompt(system_key, facts), policy, sleep
        )

    def investigator(state: SwarmState) -> dict[str, Any]:
        started = time.perf_counter()
        facts = build_facts(state["triplet"], state["match"])
        outcome = call(Task.ROOT_CAUSE, "root_cause", facts)

        note = None
        try:
            if outcome.response is None:
                raise ValueError("no model answered")
            data = json.loads(outcome.response.text)
            summary = str(data["root_cause_summary"]).strip()
            confidence = float(data["confidence_score"])
            if not 0.0 <= confidence <= 1.0 or not cites_evidence(summary, facts):
                raise ValueError("answer lacks evidence or has an invalid confidence")
            used_template = False
        except (ValueError, KeyError, TypeError) as exc:
            if outcome.response is not None:
                note = f"rejected model answer ({exc})"
            used_template = True
            summary = explain.deterministic_summary(facts)
            confidence = min(explain.CONFIDENCE_BY_TYPE[facts["exception_type"]], FALLBACK_CONFIDENCE_CAP)

        log = _log(Stage.INVESTIGATOR, started, outcome, used_template or outcome.degraded)
        return {
            "root_cause_summary": summary,
            "confidence_score": round(confidence, 2),
            "recommended_action": explain.recommended_action(facts),
            "telemetry": [log],
            "diagnostics": _diagnostics(Stage.INVESTIGATOR, outcome, note),
        }

    def ownership_router(state: SwarmState) -> dict[str, Any]:
        started = time.perf_counter()
        kind = state["match"].exception_type
        department = DEPARTMENT_BY_TYPE[kind]  # policy table decides; the model only explains
        facts = {**build_facts(state["triplet"], state["match"]), "department": department.value}
        outcome = call(Task.ROUTE_OWNERSHIP, "route_rationale", facts)
        text = outcome.response.text.strip() if outcome.response else ""
        rationale = text or explain.routing_rationale(facts, department.value)
        log = _log(Stage.ROUTER, started, outcome, outcome.degraded or not text)
        return {
            "department": department,
            "sla_hours": SLA_HOURS_BY_TYPE[kind],
            "routing_rationale": rationale,
            "telemetry": [log],
            "diagnostics": _diagnostics(Stage.ROUTER, outcome),
        }

    def drafter(state: SwarmState) -> dict[str, Any]:
        started = time.perf_counter()
        base = build_facts(state["triplet"], state["match"])
        facts = {**base, "summary": state["root_cause_summary"], "action": state["recommended_action"]}
        outcome = call(Task.DRAFT, "draft", facts)

        text, _ = redact_text(outcome.response.text.strip()) if outcome.response else ("", None)
        rejected = not (text.startswith("Subject:") and base["invoice_id"] in text)
        note = "rejected model draft (no subject line or invoice id)" if rejected and outcome.response else None
        if rejected:
            text = explain.draft_communication(base, state["root_cause_summary"], state["recommended_action"])
        log = _log(Stage.DRAFTER, started, outcome, rejected or outcome.degraded)
        return {
            "drafted_communication": text,
            "telemetry": [log],
            "diagnostics": _diagnostics(Stage.DRAFTER, outcome, note),
        }

    graph = StateGraph(SwarmState)
    graph.add_node("investigator", investigator)
    graph.add_node("router", ownership_router)
    graph.add_node("drafter", drafter)
    graph.add_edge(START, "investigator")
    graph.add_edge("investigator", "router")
    graph.add_edge("router", "drafter")
    graph.add_edge("drafter", END)
    return graph.compile()
