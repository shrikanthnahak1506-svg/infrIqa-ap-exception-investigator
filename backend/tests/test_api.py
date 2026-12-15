import json

import pytest
from fastapi.testclient import TestClient

from app.contracts import GoodsReceiptNote, GRNLine, Invoice, InvoiceLine, POLine, PurchaseOrder, Scenario
from app.data.generator import generate_triplets, scenario_counts
from app.main import create_app
from tests import fixtures


@pytest.fixture
def client(tmp_path):
    app = create_app(database_url=f"sqlite:///{tmp_path / 'api.db'}")
    with TestClient(app) as test_client:
        yield test_client


def _payload(triplet):
    return triplet.model_dump(mode="json")


def test_health_and_json_ingest_list_detail_resolve_and_audit_packet(client):
    assert client.get("/health").json() == {"status": "ok"}

    ingested = client.post("/ingest", json=_payload(fixtures.partial_delivery()))
    assert ingested.status_code == 200
    body = ingested.json()
    assert body["outcome"] == "EXCEPTION"
    ticket_id = body["ticket"]["ticket_id"]
    assert body["ticket"]["exception_type"] == "PARTIAL_DELIVERY_OVERBILL"

    listed = client.get("/exceptions", params={"department": "Warehouse & Logistics", "status": "OPEN"})
    assert listed.status_code == 200
    assert [item["ticket_id"] for item in listed.json()] == [ticket_id]

    detailed = client.get(f"/exceptions/{ticket_id}")
    assert detailed.status_code == 200
    assert detailed.json()["invoice_id"] == "INV-8841"

    resolved = client.post(
        f"/exceptions/{ticket_id}/resolve",
        json={"action": "HOLD", "actor": "qa-user", "note": "awaiting GRN evidence"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "ON_HOLD"

    packet = client.get(f"/exceptions/{ticket_id}/audit-packet")
    assert packet.status_code == 200
    assert packet.headers["content-disposition"].endswith(f'"{ticket_id}-audit-packet.json"')
    packet_json = packet.json()
    assert packet_json["ticket"]["ticket_id"] == ticket_id
    assert len(packet_json["audit_log"]) == 2
    assert len(packet_json["integrity_sha256"]) == 64


def test_ingest_persists_pipeline_telemetry_and_ops_metrics(client):
    response = client.post("/ingest", json=_payload(fixtures.partial_delivery()))
    assert response.status_code == 200
    assert {entry["stage"] for entry in response.json()["telemetry"]} >= {
        "redaction",
        "match_gate",
        "investigator",
        "router",
        "drafter",
    }

    metrics = client.get("/ops-metrics").json()
    assert metrics["total_tickets"] == 1
    assert metrics["total_telemetry_events"] >= 5
    assert metrics["tokens_used"] > 0
    assert metrics["estimated_cost_usd"] > 0
    assert metrics["naive_all_llm_cost_usd"] > metrics["estimated_cost_usd"]
    assert metrics["pii_redaction_events"] == 3
    assert metrics["fallback_rate"] == 0.0
    assert metrics["latency_by_stage"]["investigator"]["count"] == 1


def test_clean_ingest_needs_no_llm_and_json_upload_parser_is_supported(client):
    clean = fixtures.clean()
    response = client.post(
        "/ingest",
        files={"file": ("triplet.json", json.dumps(_payload(clean)), "application/json")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "AUTO_APPROVED"
    assert body["ticket"] is None
    assert sum(log["tokens_used"] for log in body["telemetry"]) == 0


def test_invalid_documents_return_needs_review_without_a_ticket(client):
    malformed = {"triplet_id": "BAD"}
    response = client.post("/ingest", json=malformed)
    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "NEEDS_REVIEW"
    assert body["ticket"] is None
    assert body["diagnostics"]


def test_end_to_end_ingesting_fifty_triplets_persists_expected_exception_count(client):
    corpus = generate_triplets(50, seed=99)
    for triplet in corpus:
        response = client.post("/ingest", json=_payload(triplet))
        assert response.status_code == 200, response.text

    tickets = client.get("/exceptions")
    assert tickets.status_code == 200
    expected = sum(amount for scenario, amount in scenario_counts(50).items() if scenario.value != "CLEAN")
    assert len(tickets.json()) == expected
    metrics = client.get("/ops-metrics").json()
    assert metrics["total_ingests"] == 50
    assert metrics["total_tickets"] == expected


def test_api_duplicate_detection_uses_previously_persisted_invoice_ids(client):
    original = fixtures.clean().model_copy(update={"triplet_id": "TRP-ORIGINAL"})
    duplicate = fixtures.clean().model_copy(
        update={"triplet_id": "TRP-DUPLICATE", "scenario": Scenario.DUPLICATE_INVOICE}
    )

    assert client.post("/ingest", json=_payload(original)).json()["outcome"] == "AUTO_APPROVED"
    response = client.post("/ingest", json=_payload(duplicate))
    assert response.status_code == 200
    assert response.json()["ticket"]["exception_type"] == "DUPLICATE_INVOICE"


def test_benchmark_compares_the_same_small_dataset_without_provider_calls(client):
    response = client.post("/benchmark", json={"corpus_size": 10, "seed": 5})
    assert response.status_code == 200
    body = response.json()
    assert body["same_dataset"] is True
    assert body["naive_is_estimate"] is True
    assert body["dataset_size"] == 10 == len(body["triplet_ids"])
    assert body["naive_all_llm"]["requests"] == 10
    assert body["tiered_routing"]["requests"] == 10
    assert body["cost_saved_usd"] > 0


def test_stretch_endpoints_reconcile_receipts_and_profile_vendor_patterns(client):
    invoice = Invoice(
        invoice_id="INV-SPLIT",
        vendor_name="Apex Industrial Supplies",
        lines=[InvoiceLine(item_code="MTR-X2", qty=100, unit_price=50)],
    )
    po = PurchaseOrder(po_id="PO-SPLIT", lines=[POLine(item_code="MTR-X2", qty=100, unit_price=50)])
    receipts = [
        GoodsReceiptNote(grn_id="GRN-A", lines=[GRNLine(item_code="MTR-X2", qty=40)]),
        GoodsReceiptNote(grn_id="GRN-B", lines=[GRNLine(item_code="MTR-X2", qty=60)]),
    ]
    reconciliation = client.post(
        "/reconcile-split-shipment",
        json={
            "triplet_id": "TRP-SPLIT",
            "invoice": invoice.model_dump(mode="json"),
            "po": po.model_dump(mode="json"),
            "receipts": [receipt.model_dump(mode="json") for receipt in receipts],
        },
    )
    assert reconciliation.status_code == 200
    assert reconciliation.json()["match"]["is_clean"] is True
    assert reconciliation.json()["triplet"]["grn"]["grn_id"] == "GRN-A+GRN-B"

    assert client.post("/ingest", json=_payload(fixtures.partial_delivery())).status_code == 200
    profiles = client.get("/vendor-patterns", params={"vendor_name": "Apex Industrial Supplies"})
    assert profiles.status_code == 200
    assert profiles.json()[0]["exception_count"] == 1
    assert profiles.json()[0]["exception_types"] == {"PARTIAL_DELIVERY_OVERBILL": 1}
