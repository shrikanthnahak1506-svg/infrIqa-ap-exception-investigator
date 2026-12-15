"""JSON and PDF document-triplet parser for the ingest API (Task #8)."""

from __future__ import annotations

import json
from io import BytesIO
from typing import Any

from pydantic import ValidationError
from pypdf import PdfReader

from app.contracts import DocumentTriplet


class DocumentParseError(ValueError):
    """Raised when an upload cannot be safely turned into a document triplet."""


def parse_json_payload(payload: Any) -> DocumentTriplet:
    try:
        return DocumentTriplet.model_validate(payload)
    except ValidationError as exc:
        raise DocumentParseError("invalid JSON document triplet") from exc


def _json_from_pdf_text(text: str) -> Any:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`").removeprefix("json").strip()
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        start, end = stripped.find("{"), stripped.rfind("}")
        if start < 0 or end <= start:
            raise DocumentParseError("PDF does not contain a JSON document triplet") from None
        try:
            return json.loads(stripped[start : end + 1])
        except json.JSONDecodeError as exc:
            raise DocumentParseError("PDF contains malformed document-triplet JSON") from exc


def parse_pdf_bytes(payload: bytes) -> DocumentTriplet:
    try:
        reader = PdfReader(BytesIO(payload))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as exc:  # noqa: BLE001 - parsing failures must become a safe 422 response
        raise DocumentParseError("unable to read PDF") from exc
    if not text.strip():
        raise DocumentParseError("PDF has no extractable text; scanned PDFs need an OCR source")
    return parse_json_payload(_json_from_pdf_text(text))


def parse_upload(payload: bytes, filename: str | None, content_type: str | None) -> DocumentTriplet:
    """Parse JSON uploads and text PDFs that embed the canonical triplet JSON."""
    suffix = (filename or "").lower().rsplit(".", 1)[-1] if "." in (filename or "") else ""
    if content_type == "application/pdf" or suffix == "pdf":
        return parse_pdf_bytes(payload)
    if content_type in {"application/json", "text/json"} or suffix == "json":
        try:
            return parse_json_payload(json.loads(payload.decode("utf-8")))
        except UnicodeDecodeError as exc:
            raise DocumentParseError("JSON upload must be UTF-8") from exc
        except json.JSONDecodeError as exc:
            raise DocumentParseError("JSON upload is malformed") from exc
    raise DocumentParseError("upload must be a .json or text-based .pdf file")
