import json

import pytest

from app.parsing import DocumentParseError, parse_upload
from tests import fixtures


def _text_pdf(text: str) -> bytes:
    """Build a minimal single-page text PDF without a third-party writer dependency."""
    stream = f"BT\n/F1 8 Tf\n72 720 Td\n({text}) Tj\nET".encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
        ),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    payload = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, body in enumerate(objects, start=1):
        offsets.append(len(payload))
        payload.extend(f"{number} 0 obj\n".encode())
        payload.extend(body)
        payload.extend(b"\nendobj\n")
    xref_offset = len(payload)
    payload.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    payload.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        payload.extend(f"{offset:010d} 00000 n \n".encode())
    payload.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode()
    )
    return bytes(payload)


def test_json_and_text_pdf_uploads_parse_to_the_authoritative_contract():
    triplet = fixtures.partial_delivery()
    raw_json = json.dumps(triplet.model_dump(mode="json")).encode()
    assert parse_upload(raw_json, "triplet.json", "application/json") == triplet

    raw_pdf = _text_pdf(raw_json.decode())
    assert parse_upload(raw_pdf, "triplet.pdf", "application/pdf") == triplet


def test_nonextractable_or_malformed_upload_is_rejected_safely():
    with pytest.raises(DocumentParseError, match="unable to read PDF"):
        parse_upload(b"not a PDF", "triplet.pdf", "application/pdf")
    with pytest.raises(DocumentParseError, match="JSON upload is malformed"):
        parse_upload(b"{bad", "triplet.json", "application/json")
