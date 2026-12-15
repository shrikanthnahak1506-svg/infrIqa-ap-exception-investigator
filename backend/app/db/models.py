"""SQLAlchemy persistence schema for the InfrIQa ledger (Tasks #4 and #15)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class shared by the migration and repository layers."""


JsonValue = dict[str, Any] | list[Any]
JSON_TYPE = JSON().with_variant(JSONB, "postgresql")


def utc_now() -> datetime:
    return datetime.now(UTC)


class TripletRecord(Base):
    __tablename__ = "triplets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    triplet_id: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    invoice_id: Mapped[str] = mapped_column(String(100), index=True)
    po_id: Mapped[str] = mapped_column(String(100), index=True)
    grn_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    vendor_name: Mapped[str] = mapped_column(String(255), index=True)
    scenario: Mapped[str | None] = mapped_column(String(64), nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ExceptionTicketRecord(Base):
    __tablename__ = "exception_tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticket_id: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    triplet_id: Mapped[str] = mapped_column(ForeignKey("triplets.triplet_id"), unique=True, index=True)
    invoice_id: Mapped[str] = mapped_column(String(100), index=True)
    po_id: Mapped[str] = mapped_column(String(100), index=True)
    grn_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    vendor_name: Mapped[str] = mapped_column(String(255), index=True)
    status: Mapped[str] = mapped_column(String(32), index=True)
    exception_type: Mapped[str] = mapped_column(String(64), index=True)
    assigned_department: Mapped[str] = mapped_column(String(80), index=True)
    confidence_score: Mapped[float] = mapped_column(Float)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    __table_args__ = (
        Index("ix_exception_tickets_status_department", "status", "assigned_department"),
    )


class TelemetryRecord(Base):
    __tablename__ = "telemetry_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    log_id: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    ticket_id: Mapped[str | None] = mapped_column(
        ForeignKey("exception_tickets.ticket_id"), nullable=True, index=True
    )
    triplet_id: Mapped[str | None] = mapped_column(ForeignKey("triplets.triplet_id"), nullable=True, index=True)
    stage: Mapped[str] = mapped_column(String(32), index=True)
    latency_ms: Mapped[int] = mapped_column(Integer)
    tokens_used: Mapped[int] = mapped_column(Integer, default=0)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    naive_all_llm_cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    model_used: Mapped[str] = mapped_column(String(120), default="none")
    pii_redaction_events: Mapped[int] = mapped_column(Integer, default=0)
    fallback_triggered: Mapped[bool] = mapped_column(Boolean, default=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)


class AuditLogRecord(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    audit_id: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    ticket_id: Mapped[str | None] = mapped_column(
        ForeignKey("exception_tickets.ticket_id"), nullable=True, index=True
    )
    triplet_id: Mapped[str | None] = mapped_column(ForeignKey("triplets.triplet_id"), nullable=True, index=True)
    actor: Mapped[str] = mapped_column(String(255))
    action: Mapped[str] = mapped_column(String(100), index=True)
    before_state: Mapped[dict[str, Any] | None] = mapped_column(JSON_TYPE, nullable=True)
    after_state: Mapped[dict[str, Any] | None] = mapped_column(JSON_TYPE, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)


class VendorRecord(Base):
    __tablename__ = "vendors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vendor_name: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
