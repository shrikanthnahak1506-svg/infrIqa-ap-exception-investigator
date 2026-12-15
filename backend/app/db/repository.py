"""Repository operations for triplets, exception tickets, telemetry and immutable audits."""

from __future__ import annotations

import hashlib
import json
import math
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Select, select
from sqlalchemy.exc import IntegrityError

from app.contracts import Department, DocumentTriplet, ExceptionTicket, TicketStatus
from app.db.database import Database
from app.db.models import AuditLogRecord, ExceptionTicketRecord, TelemetryRecord, TripletRecord, VendorRecord
from app.pipeline import PipelineResult


class NotFoundError(KeyError):
    """Raised when a requested persisted resource does not exist."""


class DuplicateTripletError(ValueError):
    """Raised when an ingest request reuses a triplet id."""


def _json_model(model: Any) -> dict[str, Any]:
    return model.model_dump(mode="json")


def _new_audit_id() -> str:
    return f"AUD-{uuid.uuid4().hex[:16]}"


def _percentile(values: list[int], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(percentile / 100 * len(ordered)) - 1))
    return float(ordered[index])


class LedgerRepository:
    """Synchronous persistence adapter with explicit, auditable state changes."""

    def __init__(self, database: Database) -> None:
        self.database = database

    def seen_invoice_ids(self) -> set[str]:
        with self.database.session() as session:
            return set(session.scalars(select(TripletRecord.invoice_id)).all())

    def _add_audit(
        self,
        session,
        *,
        action: str,
        actor: str,
        ticket_id: str | None = None,
        triplet_id: str | None = None,
        before_state: dict[str, Any] | None = None,
        after_state: dict[str, Any] | None = None,
        note: str | None = None,
    ) -> AuditLogRecord:
        record = AuditLogRecord(
            audit_id=_new_audit_id(),
            ticket_id=ticket_id,
            triplet_id=triplet_id,
            actor=actor,
            action=action,
            before_state=before_state,
            after_state=after_state,
            note=note,
        )
        session.add(record)
        return record

    def _add_triplet(self, session, triplet: DocumentTriplet) -> TripletRecord:
        record = TripletRecord(
            triplet_id=triplet.triplet_id,
            invoice_id=triplet.invoice.invoice_id,
            po_id=triplet.po.po_id,
            grn_id=triplet.grn.grn_id if triplet.grn else None,
            vendor_name=triplet.invoice.vendor_name,
            scenario=triplet.scenario.value if triplet.scenario else None,
            payload=_json_model(triplet),
        )
        session.add(record)
        return record

    def _add_ticket(self, session, triplet: DocumentTriplet, ticket: ExceptionTicket) -> ExceptionTicketRecord:
        record = ExceptionTicketRecord(
            ticket_id=ticket.ticket_id,
            triplet_id=triplet.triplet_id,
            invoice_id=ticket.invoice_id,
            po_id=ticket.po_id,
            grn_id=ticket.grn_id,
            vendor_name=ticket.vendor_name,
            status=ticket.status.value,
            exception_type=ticket.exception_type.value,
            assigned_department=ticket.assigned_department.value,
            confidence_score=ticket.confidence_score,
            payload=_json_model(ticket),
        )
        session.add(record)
        vendor = session.scalar(select(VendorRecord).where(VendorRecord.vendor_name == ticket.vendor_name))
        if vendor is None:
            session.add(VendorRecord(vendor_name=ticket.vendor_name, metadata_json={}))
        return record

    def _add_telemetry(self, session, result: PipelineResult, triplet_id: str | None) -> None:
        ticket_id = result.ticket.ticket_id if result.ticket else None
        for log in result.telemetry:
            payload = _json_model(log)
            session.add(
                TelemetryRecord(
                    log_id=log.log_id,
                    ticket_id=ticket_id,
                    triplet_id=triplet_id,
                    stage=log.stage.value,
                    latency_ms=log.latency_ms,
                    tokens_used=log.tokens_used,
                    estimated_cost_usd=log.estimated_cost_usd,
                    naive_all_llm_cost_usd=log.naive_all_llm_cost_usd,
                    model_used=log.model_used,
                    pii_redaction_events=log.pii_redaction_events,
                    fallback_triggered=log.fallback_triggered,
                    payload=payload,
                    created_at=log.created_at,
                )
            )

    def persist_result(
        self,
        triplet: DocumentTriplet | None,
        result: PipelineResult,
        *,
        actor: str = "ingest-api",
    ) -> None:
        """Persist an ingest outcome and its telemetry in one transaction."""
        try:
            with self.database.session() as session:
                if triplet is not None:
                    self._add_triplet(session, triplet)
                    # Explicitly flush parent rows before dependent ticket/telemetry rows.
                    # SQLAlchemy has no ORM relationship for these string-key foreign keys.
                    session.flush()

                triplet_id = triplet.triplet_id if triplet else None
                if result.ticket is not None and triplet is not None:
                    self._add_ticket(session, triplet, result.ticket)
                    session.flush()
                self._add_telemetry(session, result, triplet_id)

                if result.ticket is not None and triplet is not None:
                    action = "INGEST_EXCEPTION"
                    after_state: dict[str, Any] = {
                        "outcome": result.outcome.value,
                        "status": result.ticket.status.value,
                        "ticket_id": result.ticket.ticket_id,
                    }
                    self._add_audit(
                        session,
                        action=action,
                        actor=actor,
                        ticket_id=result.ticket.ticket_id,
                        triplet_id=triplet.triplet_id,
                        after_state=after_state,
                        note="; ".join(result.diagnostics) or None,
                    )
                else:
                    action = f"INGEST_{result.outcome.value}"
                    self._add_audit(
                        session,
                        action=action,
                        actor=actor,
                        triplet_id=triplet_id,
                        after_state={"outcome": result.outcome.value, "diagnostics": result.diagnostics},
                        note="; ".join(result.diagnostics) or None,
                    )
        except IntegrityError as exc:
            message = str(exc.orig).lower() if exc.orig is not None else str(exc).lower()
            if "unique constraint failed: triplets.triplet_id" in message or (
                "duplicate key" in message and "triplet_id" in message
            ):
                triplet_label = triplet.triplet_id if triplet else "?"
                raise DuplicateTripletError(f"triplet {triplet_label} was already ingested") from exc
            raise

    def list_tickets(
        self,
        department: Department | None = None,
        status: TicketStatus | None = None,
    ) -> list[ExceptionTicket]:
        statement: Select = select(ExceptionTicketRecord).order_by(ExceptionTicketRecord.created_at.desc())
        if department is not None:
            statement = statement.where(ExceptionTicketRecord.assigned_department == department.value)
        if status is not None:
            statement = statement.where(ExceptionTicketRecord.status == status.value)
        with self.database.session() as session:
            records = session.scalars(statement).all()
            return [ExceptionTicket.model_validate(record.payload) for record in records]

    def get_ticket(self, ticket_id: str) -> ExceptionTicket:
        with self.database.session() as session:
            record = session.scalar(select(ExceptionTicketRecord).where(ExceptionTicketRecord.ticket_id == ticket_id))
            if record is None:
                raise NotFoundError(ticket_id)
            return ExceptionTicket.model_validate(record.payload)

    def resolve_ticket(
        self,
        ticket_id: str,
        status: TicketStatus,
        *,
        action: str,
        actor: str,
        note: str | None = None,
    ) -> ExceptionTicket:
        with self.database.session() as session:
            record = session.scalar(select(ExceptionTicketRecord).where(ExceptionTicketRecord.ticket_id == ticket_id))
            if record is None:
                raise NotFoundError(ticket_id)
            before = ExceptionTicket.model_validate(record.payload)
            after = before.model_copy(update={"status": status})
            record.status = status.value
            record.payload = _json_model(after)
            record.updated_at = datetime.now(UTC)
            self._add_audit(
                session,
                action=action,
                actor=actor,
                ticket_id=ticket_id,
                triplet_id=record.triplet_id,
                before_state={"status": before.status.value},
                after_state={"status": after.status.value},
                note=note,
            )
            return after

    def audit_entries(self, ticket_id: str | None = None) -> list[dict[str, Any]]:
        statement: Select = select(AuditLogRecord).order_by(AuditLogRecord.created_at.asc(), AuditLogRecord.id.asc())
        if ticket_id is not None:
            statement = statement.where(AuditLogRecord.ticket_id == ticket_id)
        with self.database.session() as session:
            records = session.scalars(statement).all()
            return [
                {
                    "audit_id": record.audit_id,
                    "ticket_id": record.ticket_id,
                    "triplet_id": record.triplet_id,
                    "actor": record.actor,
                    "action": record.action,
                    "before_state": record.before_state,
                    "after_state": record.after_state,
                    "note": record.note,
                    "created_at": record.created_at.isoformat(),
                }
                for record in records
            ]

    def ops_metrics(self) -> dict[str, Any]:
        with self.database.session() as session:
            logs = session.scalars(select(TelemetryRecord)).all()
            tickets = session.scalars(select(ExceptionTicketRecord)).all()
            audits = session.scalars(select(AuditLogRecord)).all()

        latency_by_stage: dict[str, list[int]] = defaultdict(list)
        for log in logs:
            latency_by_stage[log.stage].append(log.latency_ms)

        stage_metrics = {
            stage: {
                "count": len(latencies),
                "average_latency_ms": round(sum(latencies) / len(latencies), 2),
                "p95_latency_ms": _percentile(latencies, 95),
            }
            for stage, latencies in sorted(latency_by_stage.items())
        }
        total_latency = [log.latency_ms for log in logs]
        total_cost = round(sum(log.estimated_cost_usd for log in logs), 6)
        naive_cost = round(sum(log.naive_all_llm_cost_usd for log in logs), 6)
        fallback_count = sum(1 for log in logs if log.fallback_triggered)
        pii_events = sum(log.pii_redaction_events for log in logs)
        ingestion_audits = [audit for audit in audits if audit.action.startswith("INGEST_")]
        failed_ingests = sum(1 for audit in ingestion_audits if audit.action == "INGEST_NEEDS_REVIEW")
        route_counts: dict[str, int] = defaultdict(int)
        for ticket in tickets:
            route_counts[ticket.assigned_department] += 1

        if logs:
            earliest = min(log.created_at for log in logs)
            latest = max(log.created_at for log in logs)
            elapsed_hours = max((latest - earliest).total_seconds() / 3600, 1.0)
        else:
            elapsed_hours = 1.0

        return {
            "total_telemetry_events": len(logs),
            "total_tickets": len(tickets),
            "total_ingests": len(ingestion_audits),
            "failed_ingests": failed_ingests,
            "error_rate": round(failed_ingests / len(ingestion_audits), 6) if ingestion_audits else 0.0,
            "latency_by_stage": stage_metrics,
            "p95_latency_ms": _percentile(total_latency, 95),
            "tokens_used": sum(log.tokens_used for log in logs),
            "estimated_cost_usd": total_cost,
            "naive_all_llm_cost_usd": naive_cost,
            "cost_saved_usd": round(max(naive_cost - total_cost, 0.0), 6),
            "cost_per_hour_usd": round(total_cost / elapsed_hours, 6),
            "pii_redaction_events": pii_events,
            "fallback_count": fallback_count,
            "fallback_rate": round(fallback_count / len(logs), 6) if logs else 0.0,
            "routing_distribution": dict(sorted(route_counts.items())),
        }

    def vendor_patterns(self, vendor_name: str | None = None) -> list[dict[str, Any]]:
        with self.database.session() as session:
            statement: Select = select(ExceptionTicketRecord)
            if vendor_name:
                statement = statement.where(ExceptionTicketRecord.vendor_name == vendor_name)
            records = session.scalars(statement).all()

        grouped: dict[str, dict[str, Any]] = {}
        for record in records:
            ticket = ExceptionTicket.model_validate(record.payload)
            profile = grouped.setdefault(
                ticket.vendor_name,
                {
                    "vendor_name": ticket.vendor_name,
                    "exception_count": 0,
                    "total_variance_amount": 0.0,
                    "average_confidence_score": 0.0,
                    "exception_types": defaultdict(int),
                },
            )
            profile["exception_count"] += 1
            profile["total_variance_amount"] += sum(diff.variance_amount for diff in ticket.line_item_diffs)
            profile["average_confidence_score"] += ticket.confidence_score
            profile["exception_types"][ticket.exception_type.value] += 1

        result: list[dict[str, Any]] = []
        for profile in grouped.values():
            count = profile["exception_count"]
            result.append(
                {
                    "vendor_name": profile["vendor_name"],
                    "exception_count": count,
                    "total_variance_amount": round(profile["total_variance_amount"], 2),
                    "average_confidence_score": round(profile["average_confidence_score"] / count, 4),
                    "exception_types": dict(sorted(profile["exception_types"].items())),
                }
            )
        return sorted(result, key=lambda profile: (-profile["exception_count"], profile["vendor_name"]))

    def audit_packet(self, ticket_id: str) -> dict[str, Any]:
        with self.database.session() as session:
            ticket_statement = select(ExceptionTicketRecord).where(ExceptionTicketRecord.ticket_id == ticket_id)
            ticket_record = session.scalar(ticket_statement)
            if ticket_record is None:
                raise NotFoundError(ticket_id)
            triplet = session.scalar(select(TripletRecord).where(TripletRecord.triplet_id == ticket_record.triplet_id))
            telemetry = session.scalars(
                select(TelemetryRecord)
                .where(TelemetryRecord.ticket_id == ticket_id)
                .order_by(TelemetryRecord.created_at.asc())
            ).all()

        packet: dict[str, Any] = {
            "packet_version": "1.0",
            "exported_at": datetime.now(UTC).isoformat(),
            "ticket": ticket_record.payload,
            "triplet": triplet.payload if triplet else None,
            "telemetry": [record.payload for record in telemetry],
            "audit_log": self.audit_entries(ticket_id),
        }
        canonical = json.dumps(packet, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
        packet["integrity_sha256"] = hashlib.sha256(canonical).hexdigest()
        return packet
