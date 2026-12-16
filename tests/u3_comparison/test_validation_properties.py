from hypothesis import given, settings, strategies as st
from research_tracker.agent.validation import (
    ALL_KINDS,
    InvalidOutput,
    LabelContext,
    LabelOutput,
    validate_classification,
)
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.models import PassageRef
from tests.u3_comparison.conftest import build_store

STORE = build_store(FakeModelClient())
CONTEXT = LabelContext(
    kinds=ALL_KINDS,
    sections={section.section_id: section for section in STORE.list_sections(1)},
    relevant_ids=STORE.relevant_paper_ids(1),
)
PAPERS = ["NEW", 1, 2, 3, 4]
CHUNKS = ["p1-c1", "p2-c1"]

keys = st.tuples(st.sampled_from(PAPERS), st.sampled_from(CHUNKS))


def as_reference(key):
    paper_id, chunk_id = key
    return PassageRef(paper_id=paper_id, chunk_id=chunk_id, pdf_page=1)


relevant_keys = st.tuples(st.sampled_from(["NEW", 1, 2, 3]), st.sampled_from(CHUNKS))


@st.composite
def citable_sets(draw):
    items = draw(st.sets(relevant_keys, min_size=1, max_size=8))
    if draw(st.integers(0, 3)) == 0:
        # a not-relevant paper's passage must never become citable.
        items.add((4, draw(st.sampled_from(CHUNKS))))
    return {key: as_reference(key) for key in items}


GOOD_FIELDS = {
    "new_angle": {"new_section_name": "Lab memory studies"},
    "not_relevant": {},
    "adds_to": {"section_id": 1, "relationship": "agrees"},
    "redundant": {"redundant_with_paper_id": 1},
}


@st.composite
def cases(draw):
    seen = draw(citable_sets())
    # most citations come from the citable set, so accepted labels are common.
    inside = list(seen) or [("NEW", "p1-c1")]
    chosen = draw(st.lists(st.sampled_from(inside), min_size=1, max_size=5))
    if draw(st.integers(0, 3)) == 0:
        chosen.append(draw(keys))
    kind = draw(st.sampled_from(sorted(ALL_KINDS)))
    value = {
        "kind": kind,
        "reason": draw(st.sampled_from(["One sentence.", "One sentence.", " "])),
        "citations": [{"paper_id": key[0], "chunk_id": key[1]} for key in chosen],
    }
    if draw(st.integers(0, 3)) > 0:
        # usually the fields match the kind, so validation reaches the citations.
        value.update(GOOD_FIELDS[kind])
        return seen, value
    value.update(
        section_id=draw(st.sampled_from([None, 1, 2, 9])),
        new_section_name=draw(
            st.sampled_from([None, "Lab memory studies", "Note review timing"])
        ),
        redundant_with_paper_id=draw(st.sampled_from([None, 1, 2, 3, 4])),
        relationship=draw(st.sampled_from([None, "agrees", "unclear"])),
        related_section_ids=draw(st.lists(st.sampled_from([1, 2, 9]), max_size=2)),
    )
    return seen, value


# about 7 in 100 generated labels pass validation, so 300 examples check about 20.
@settings(max_examples=300)
@given(cases())
def test_never_accepts_a_citation_outside_the_citable_set(case):
    seen, value = case
    raw = LabelOutput.model_validate(value)
    try:
        result = validate_classification(raw, seen, STORE, CONTEXT)
    except InvalidOutput:
        return
    for citation in result.citations:
        key = (citation.paper_id, citation.chunk_id)
        assert key in seen
        assert seen[key] == citation
        assert citation.paper_id != 4
