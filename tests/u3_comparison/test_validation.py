import json
import pytest
from research_tracker.agent.validation import (
    ALL_KINDS,
    FIRST_KINDS,
    InvalidOutput,
    LabelContext,
    LabelOutput,
    parse_label,
    validate_classification,
)
from research_tracker.models import PassageRef
from tests.u3_comparison.conftest import cite, label


def ref(paper_id, chunk_id="p1-c1", page=1):
    return PassageRef(paper_id=paper_id, chunk_id=chunk_id, pdf_page=page)


@pytest.fixture
def seen():
    references = [
        ref("NEW"),
        ref("NEW", "p2-c1", 2),
        ref(1),
        ref(2),
        ref(3),
        ref(3, "p2-c1", 2),
    ]
    return {(item.paper_id, item.chunk_id): item for item in references}


@pytest.fixture
def context(store):
    sections = {section.section_id: section for section in store.list_sections(1)}
    return LabelContext(
        kinds=ALL_KINDS, sections=sections, relevant_ids=store.relevant_paper_ids(1)
    )


def check(value, seen, store, context):
    raw = LabelOutput.model_validate(value)
    return validate_classification(raw, seen, store, context)


def code_of(value, seen, store, context):
    with pytest.raises(InvalidOutput) as error:
        check(value, seen, store, context)
    return error.value.code


def test_valid_addition(seen, store, context):
    result = check(label(), seen, store, context)
    assert result.kind == "adds_to" and result.section_id == 1
    assert result.relationship == "agrees"
    assert [item.paper_id for item in result.citations] == ["NEW", 1]


def test_page_numbers_come_from_the_citable_set(seen, store, context):
    value = label(citations=[cite("NEW", "p2-c1"), cite(2)])
    result = check(value, seen, store, context)
    assert result.citations[0].pdf_page == 2


def test_wrong_kind_on_first_path(seen, store):
    context = LabelContext(kinds=FIRST_KINDS)
    assert code_of(label(), seen, store, context) == "wrong_kind"


def test_duplicate_citations_are_merged(seen, store, context):
    value = label(citations=[cite("NEW"), cite("NEW"), cite(1)])
    assert len(check(value, seen, store, context).citations) == 2


@pytest.mark.parametrize("count", [0, 7])
def test_citation_count(seen, store, context, count):
    pool = [cite("NEW"), cite("NEW", "p2-c1"), cite(1), cite(2), cite(3)]
    pool.append(cite(3, "p2-c1"))
    pool.append({"paper_id": 3, "chunk_id": "p9-c1"})
    value = label(citations=pool[:count])
    assert code_of(value, seen, store, context) == "no_citations"


def test_unseen_citation(seen, store, context):
    value = label(citations=[cite("NEW"), cite(1, "p2-c1")])
    assert code_of(value, seen, store, context) == "unseen_citation"


def test_not_relevant_paper_citation_is_unseen(seen, store, context):
    seen[(4, "p1-c1")] = ref(4)
    value = label(citations=[cite("NEW"), cite(4)])
    assert code_of(value, seen, store, context) == "unseen_citation"


def test_new_angle_and_unused_fields_cleared(seen, store, context):
    value = label("new_angle", section_id=2, relationship="agrees")
    result = check(value, seen, store, context)
    assert result.new_section_name == "Lab memory studies"
    assert result.section_id is None and result.relationship is None


@pytest.mark.parametrize(
    "name",
    [
        "",
        "one two three four five six seven eight nine",
        "x" * 61,
        "note REVIEW   timing",
    ],
)
def test_bad_section_name(seen, store, context, name):
    value = label("new_angle", new_section_name=name)
    assert code_of(value, seen, store, context) == "bad_section_name"


def test_single_paper_labels_cite_only_the_new_paper(seen, store, context):
    for kind in ("new_angle", "not_relevant"):
        value = label(kind, citations=[cite("NEW"), cite(1)])
        assert code_of(value, seen, store, context) == "wrong_paper"


def test_not_relevant_drops_related_sections(seen, store, context):
    value = label("not_relevant", related_section_ids=[1, 2])
    result = check(value, seen, store, context)
    assert result.related_section_ids == [] and result.section_id is None


def test_addition_errors(seen, store, context):
    assert code_of(label(section_id=9), seen, store, context) == "bad_section"
    assert code_of(label(relationship=None), seen, store, context) == (
        "no_relationship"
    )


def test_addition_needs_a_paper_from_the_named_section(seen, store, context):
    value = label(section_id=1, citations=[cite("NEW"), cite(3)])
    assert code_of(value, seen, store, context) == "missing_both_papers"
    value = label(section_id=1, citations=[cite(1), cite(2)])
    assert code_of(value, seen, store, context) == "missing_both_papers"


def test_redundant_section_comes_from_target(seen, store, context):
    value = label(
        "redundant",
        redundant_with_paper_id=3,
        section_id=1,
        related_section_ids=[2, 1],
        citations=[cite("NEW"), cite(3)],
    )
    result = check(value, seen, store, context)
    assert result.section_id == 2
    assert result.related_section_ids == [1]


def test_redundant_errors(seen, store, context):
    value = label("redundant", redundant_with_paper_id=4)
    assert code_of(value, seen, store, context) == "bad_target"
    value = label("redundant", redundant_with_paper_id=2)
    assert code_of(value, seen, store, context) == "missing_both_papers"


@pytest.mark.parametrize("related", [[2, 2], [9], [1], [2, 1, 2]])
def test_bad_related(seen, store, context, related):
    value = label(related_section_ids=related)
    assert code_of(value, seen, store, context) == "bad_related"


def test_new_angle_may_name_existing_related_sections(seen, store, context):
    value = label("new_angle", related_section_ids=[1, 2])
    assert check(value, seen, store, context).related_section_ids == [1, 2]


def test_reason_rules(seen, store, context):
    assert code_of(label(reason="   "), seen, store, context) == "no_reason"
    result = check(label(reason="word " * 100), seen, store, context)
    assert len(result.reason) <= 300 and result.reason.endswith("\u2026")


def test_parse_plain_json():
    assert parse_label(json.dumps(label())).kind == "adds_to"


def test_parse_fenced_json():
    assert parse_label("```json\n" + json.dumps(label()) + "\n```").kind == "adds_to"


def test_parse_json_with_text_around_it():
    raw = "Here is the label:\n" + json.dumps(label()) + "\nThanks."
    assert parse_label(raw).section_id == 1


def test_parse_string_paper_ids():
    value = label(citations=[cite("NEW"), {"paper_id": "1", "chunk_id": "p1-c1"}])
    assert parse_label(json.dumps(value)).citations[1].paper_id == 1


@pytest.mark.parametrize(
    "raw", ["", None, "no json here", '{"kind": "adds_to",', '{"kind": "maybe"}']
)
def test_parse_broken_json(raw):
    with pytest.raises(InvalidOutput) as error:
        parse_label(raw)
    assert error.value.code == "bad_json"
