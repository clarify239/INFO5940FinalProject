from hypothesis import given, settings, strategies as st
from research_tracker.models import Card, Classification, PassageRef
from tests.u0_foundation.strategies import cards, classifications, references


@given(cards())
def test_card_round_trip(card):
    assert Card.model_validate_json(card.model_dump_json()) == card


@given(classifications())
def test_label_round_trip(label):
    restored = Classification.model_validate_json(label.model_dump_json())
    assert restored == label
    assert len(set(restored.related_section_ids)) == len(restored.related_section_ids)
    assert restored.section_id not in restored.related_section_ids
    if restored.kind == "not_relevant":
        assert restored.section_id is None and not restored.related_section_ids


@given(references)
def test_reference_round_trip(ref):
    restored = PassageRef.model_validate_json(ref.model_dump_json())
    assert {ref: "retrieved"}[restored] == "retrieved"
    alternate = ref.model_copy(update={"paper_id": 101})
    assert ref != alternate
    assert ref.pdf_page > 0
