import pytest
from pydantic import ValidationError
from research_tracker.models import (
    CardOutput,
    Classification,
    Finding,
    PassageRef,
    RawQuote,
    Chunk,
)


@pytest.mark.parametrize(
    "extra", [{"status": "verified"}, {"paper_id": 1}, {"committed": True}]
)
def test_raw_quote_rejects_application_fields(extra):
    with pytest.raises(ValidationError):
        RawQuote(text="Evidence", pdf_page=1, **extra)


@pytest.mark.parametrize("page", [0, -1, True, "1"])
def test_invalid_reference_page(page):
    with pytest.raises(ValidationError):
        PassageRef(paper_id="NEW", chunk_id="p1", pdf_page=page)


def card_values(**changes):
    values = {
        "methods": "Survey of students",
        "limitations": "Not stated in the paper",
        "findings": [
            Finding(
                text="Evidence",
                passages=[PassageRef(paper_id="NEW", chunk_id="p1", pdf_page=1)],
            )
        ],
        "quotes": [RawQuote(text="Evidence", pdf_page=1)],
    }
    values.update(changes)
    return values


def test_missing_metadata_is_typed():
    card = CardOutput(
        title="unavailable", year="unavailable", authors=[], **card_values()
    )
    assert card.title is None and card.year is None and card.authors is None
    assert CardOutput.model_validate_json(card.model_dump_json()) == card


def test_zero_findings_need_a_reason():
    card = CardOutput(**card_values(findings=[], no_findings_reason="Off topic."))
    assert card.findings == []
    with pytest.raises(ValidationError):
        CardOutput(**card_values(findings=[]))


def test_reason_not_allowed_with_findings():
    with pytest.raises(ValidationError):
        CardOutput(**card_values(no_findings_reason="Off topic."))


def test_at_most_five_findings():
    finding = card_values()["findings"][0]
    CardOutput(**card_values(findings=[finding] * 5))
    with pytest.raises(ValidationError):
        CardOutput(**card_values(findings=[finding] * 6))


@pytest.mark.parametrize("field", ["methods", "limitations"])
@pytest.mark.parametrize("value", ["", "   ", "unavailable", "Unavailable", None])
def test_methods_and_limitations_required(field, value):
    with pytest.raises(ValidationError):
        CardOutput(**card_values(**{field: value}))


@pytest.mark.parametrize(
    "label",
    [
        {"kind": "redundant"},
        {"kind": "adds_to", "section_id": 1},
        {"kind": "new_angle", "new_section_name": "A", "section_id": 1},
        {"kind": "not_relevant", "related_section_ids": [1]},
        {
            "kind": "adds_to",
            "section_id": 1,
            "relationship": "agrees",
            "related_section_ids": [1],
        },
    ],
)
def test_impossible_label_fields_rejected(label):
    with pytest.raises(ValidationError):
        Classification(
            reason="Reason",
            citations=[PassageRef(paper_id="NEW", chunk_id="p1", pdf_page=1)],
            **label,
        )


def test_reference_is_immutable():
    ref = PassageRef(paper_id="NEW", chunk_id="p1", pdf_page=1)
    with pytest.raises(ValidationError):
        ref.pdf_page = 2


def test_chunk_span_length():
    with pytest.raises(ValidationError):
        Chunk(chunk_id="p1", pdf_page=1, text="abc", start_offset=0, end_offset=2)


def test_digest_and_pdf_bytes(draft_factory):
    draft = draft_factory()
    with pytest.raises(ValidationError):
        type(draft.extracted)(
            **{**draft.extracted.model_dump(), "data": b"test", "sha256": "BAD"}
        )
    assert "data" not in draft.extracted.model_dump()


def test_fake_resolves_summary_citations(draft_factory):
    from tests.fakes.fake_store import FakeTrackerStore

    store = FakeTrackerStore()
    tracker = store.create_tracker("Question")
    paper = store.commit(tracker, draft_factory())
    saved = store._drafts[paper.paper_id]
    assert saved.tracker_update.citations[0].paper_id == paper.paper_id


def test_fake_reports_unsupported_work():
    from research_tracker.errors import NotImplementedFeature
    from tests.fakes.fake_store import FakeTrackerStore

    store = FakeTrackerStore()
    # u5 extended the fake with jobs, notices and cleanup. only files stay real-store work.
    assert store.cleanup_uncommitted() == []
    with pytest.raises(NotImplementedFeature):
        store.pdf_path(1)
    with pytest.raises(NotImplementedFeature):
        store.write_tracker_md(1)
