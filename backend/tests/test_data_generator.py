import json

from app.contracts import DocumentTriplet, Scenario
from app.data.generator import DEFAULT_SEED, distribution, generate_triplets, scenario_counts, write_dataset


def test_default_corpus_has_deterministic_schema_valid_distribution():
    first = generate_triplets(100, DEFAULT_SEED)
    second = generate_triplets(100, DEFAULT_SEED)

    assert [triplet.model_dump(mode="json") for triplet in first] == [
        triplet.model_dump(mode="json") for triplet in second
    ]
    assert distribution(first) == {
        Scenario.CLEAN: 60,
        Scenario.PARTIAL_DELIVERY_OVERBILL: 15,
        Scenario.PRICE_VARIANCE: 10,
        Scenario.MISSING_GRN: 10,
        Scenario.DUPLICATE_INVOICE: 5,
    }
    assert all(DocumentTriplet.model_validate_json(item.model_dump_json()) == item for item in first)


def test_fifty_record_corpus_uses_largest_remainder_distribution_and_late_duplicates():
    corpus = generate_triplets(50, seed=7)
    assert distribution(corpus) == scenario_counts(50)

    seen = set()
    duplicates = 0
    for triplet in corpus:
        if triplet.scenario is Scenario.DUPLICATE_INVOICE:
            assert triplet.invoice.invoice_id in seen
            duplicates += 1
        seen.add(triplet.invoice.invoice_id)
    assert duplicates == scenario_counts(50)[Scenario.DUPLICATE_INVOICE]


def test_write_dataset_is_a_one_command_json_demo(tmp_path):
    output = tmp_path / "triplets.json"
    triplets = write_dataset(output, count=50, seed=11)

    payload = json.loads(output.read_text(encoding="utf-8"))
    assert len(payload) == len(triplets) == 50
    parsed = [DocumentTriplet.model_validate(item) for item in payload]
    assert distribution(parsed) == scenario_counts(50)
