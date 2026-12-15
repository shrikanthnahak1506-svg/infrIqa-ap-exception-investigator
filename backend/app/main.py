"""FastAPI application for InfrIQa's AP exception-investigation workflow.

The API defaults to deterministic fake models, so all local demos and CI tests run
without credentials or network access. Set ``DATABASE_URL`` to a PostgreSQL URL for
the production ledger; SQLite remains supported for isolated tests and demos.
"""

from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager
from enum import Enum
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.datastructures import UploadFile

from app.agents.llm import FakeLLM
from app.benchmarking import run_benchmark
from app.contracts import (
    Department,
    DocumentTriplet,
    ExceptionTicket,
    GoodsReceiptNote,
    Invoice,
    PurchaseOrder,
    TelemetryLog,
    TicketStatus,
)
from app.db.database import Database
from app.db.repository import DuplicateTripletError, LedgerRepository, NotFoundError
from app.guardrails.redaction import redact_triplet
from app.parsing import DocumentParseError, parse_json_payload, parse_upload
from app.pipeline import Outcome, Pipeline, PipelineResult
from app.routing import ModelRouter
from app.stretch import reconcile_split_shipments

DEFAULT_DATABASE_URL = "sqlite:///./infriqa.db"


class IngestResponse(BaseModel):
    outcome: Outcome
    triplet_id: str | None = None
    ticket: ExceptionTicket | None = None
    telemetry: list[TelemetryLog]
    diagnostics: list[str]


class ResolutionAction(str, Enum):
    APPROVE = "APPROVE"
    HOLD = "HOLD"
    ESCALATE = "ESCALATE"
    SEND_DISPUTE = "SEND_DISPUTE"
    RESOLVE = "RESOLVE"


class ResolveRequest(BaseModel):
    action: ResolutionAction
    actor: str = Field(default="api-user", min_length=1, max_length=255)
    note: str | None = Field(default=None, max_length=2000)


class BenchmarkRequest(BaseModel):
    corpus_size: int = Field(default=100, ge=1, le=1_000)
    seed: int = 2026
    triplets: list[DocumentTriplet] | None = None


class SplitShipmentRequest(BaseModel):
    triplet_id: str = Field(min_length=1, max_length=100)
    invoice: Invoice
    po: PurchaseOrder
    receipts: list[GoodsReceiptNote] = Field(min_length=1)


_RESOLUTION_STATUS = {
    ResolutionAction.APPROVE: TicketStatus.RESOLVED,
    ResolutionAction.RESOLVE: TicketStatus.RESOLVED,
    ResolutionAction.HOLD: TicketStatus.ON_HOLD,
    ResolutionAction.ESCALATE: TicketStatus.ESCALATED,
    ResolutionAction.SEND_DISPUTE: TicketStatus.ON_HOLD,
}
_STATUS_QUERY = Query(default=None, alias="status")


def _default_router() -> ModelRouter:
    return ModelRouter(light=FakeLLM("fake-light"), reasoning=FakeLLM("fake-reasoning"))


def _ingest_response(result: PipelineResult, triplet_id: str | None = None) -> IngestResponse:
    return IngestResponse(
        outcome=result.outcome,
        triplet_id=triplet_id,
        ticket=result.ticket,
        telemetry=result.telemetry,
        diagnostics=result.diagnostics,
    )


def _redact_audit_packet(packet: dict[str, Any]) -> dict[str, Any]:
    """Prevent the export endpoint from returning raw structured PII from source documents."""
    triplet_payload = packet.get("triplet")
    if isinstance(triplet_payload, dict):
        triplet = DocumentTriplet.model_validate(triplet_payload)
        packet = {**packet, "triplet": redact_triplet(triplet).triplet.model_dump(mode="json")}
    return packet


def _repository(request: Request) -> LedgerRepository:
    return request.app.state.repository


def _pipeline(request: Request) -> Pipeline:
    return request.app.state.pipeline


def create_app(
    *,
    database_url: str | None = None,
    router: ModelRouter | None = None,
    auto_migrate: bool = True,
) -> FastAPI:
    """Create an isolated application instance for production, demos or API tests."""
    database = Database(database_url or os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL))
    selected_router = router or _default_router()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if auto_migrate:
            database.migrate()
        app.state.database = database
        app.state.repository = LedgerRepository(database)
        app.state.pipeline = Pipeline(selected_router)
        yield
        database.dispose()

    app = FastAPI(
        title="InfrIQa AP Exception Investigator",
        version="0.2.0",
        description="Deterministic three-way matching with evidence-backed exception investigations.",
        lifespan=lifespan,
    )

    @app.get("/health")
    def health(request: Request) -> dict[str, str]:
        try:
            _repository(request).database.ping()
        except Exception as exc:  # noqa: BLE001 - health must report a safe failure
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="database unavailable") from exc
        return {"status": "ok"}

    @app.post("/ingest", response_model=IngestResponse)
    async def ingest(request: Request) -> IngestResponse:
        repo, pipeline = _repository(request), _pipeline(request)
        content_type = request.headers.get("content-type", "").split(";", 1)[0].lower()

        if content_type == "application/json":
            try:
                payload = await request.json()
            except json.JSONDecodeError:
                result = pipeline.process_payload("{invalid json")
                repo.persist_result(None, result)
                return _ingest_response(result)
            try:
                triplet = parse_json_payload(payload)
            except DocumentParseError:
                result = pipeline.process_payload(payload)
                repo.persist_result(None, result)
                return _ingest_response(result)
        elif content_type == "multipart/form-data":
            form = await request.form()
            upload = form.get("file") or form.get("document")
            if not isinstance(upload, UploadFile):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="multipart upload needs file",
                )
            try:
                triplet = parse_upload(await upload.read(), upload.filename, upload.content_type)
            except DocumentParseError as exc:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
        else:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="use application/json or multipart/form-data with a .json or .pdf file",
            )

        # Parse once, then invoke the full redact -> gate -> swarm pipeline exactly once.
        result = pipeline.process(
            triplet,
            seen_invoice_ids=repo.seen_invoice_ids(),
            ticket_id=f"EXC-{triplet.triplet_id}",
        )
        try:
            repo.persist_result(triplet, result)
        except DuplicateTripletError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
        return _ingest_response(result, triplet.triplet_id)

    @app.get("/exceptions", response_model=list[ExceptionTicket])
    def list_exceptions(
        request: Request,
        department: Department | None = None,
        ticket_status: TicketStatus | None = _STATUS_QUERY,
    ) -> list[ExceptionTicket]:
        return _repository(request).list_tickets(department=department, status=ticket_status)

    @app.get("/exceptions/{ticket_id}", response_model=ExceptionTicket)
    def get_exception(ticket_id: str, request: Request) -> ExceptionTicket:
        try:
            return _repository(request).get_ticket(ticket_id)
        except NotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ticket not found") from exc

    @app.post("/exceptions/{ticket_id}/resolve", response_model=ExceptionTicket)
    def resolve_exception(ticket_id: str, payload: ResolveRequest, request: Request) -> ExceptionTicket:
        try:
            return _repository(request).resolve_ticket(
                ticket_id,
                _RESOLUTION_STATUS[payload.action],
                action=payload.action.value,
                actor=payload.actor,
                note=payload.note,
            )
        except NotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ticket not found") from exc

    @app.get("/ops-metrics")
    def ops_metrics(request: Request) -> dict:
        return _repository(request).ops_metrics()

    @app.post("/benchmark")
    def benchmark(payload: BenchmarkRequest, request: Request) -> dict:
        router_for_benchmark = _pipeline(request).router
        try:
            return run_benchmark(
                router_for_benchmark,
                payload.triplets,
                corpus_size=payload.corpus_size,
                seed=payload.seed,
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    @app.post("/reconcile-split-shipment")
    def reconcile_split_shipment(payload: SplitShipmentRequest) -> dict:
        receipt_ids = [receipt.grn_id for receipt in payload.receipts]
        if len(receipt_ids) != len(set(receipt_ids)):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="each split-shipment GRN id may be submitted only once",
            )
        triplet, match = reconcile_split_shipments(
            triplet_id=payload.triplet_id,
            invoice=payload.invoice,
            po=payload.po,
            receipts=payload.receipts,
        )
        return {
            "triplet": triplet.model_dump(mode="json"),
            "match": {
                "is_clean": match.is_clean,
                "exception_type": match.exception_type.value if match.exception_type else None,
                "line_item_diffs": [diff.model_dump(mode="json") for diff in match.line_diffs],
                "evidence": match.evidence,
                "total_variance": match.total_variance,
            },
        }

    @app.get("/vendor-patterns")
    def vendor_patterns(request: Request, vendor_name: str | None = None) -> list[dict]:
        return _repository(request).vendor_patterns(vendor_name)

    @app.get("/exceptions/{ticket_id}/audit-packet")
    def export_audit_packet(ticket_id: str, request: Request) -> JSONResponse:
        try:
            packet = _redact_audit_packet(_repository(request).audit_packet(ticket_id))
        except NotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ticket not found") from exc
        return JSONResponse(
            packet,
            headers={"Content-Disposition": f'attachment; filename="{ticket_id}-audit-packet.json"'},
        )

    return app


app = create_app()
