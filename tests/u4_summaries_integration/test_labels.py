import json
from pathlib import Path
import pytest
from hypothesis import given, settings as hyp_settings
from hypothesis import strategies as st
from research_tracker.evaluate.labels import (
    ExpectedLabel,
    LabelFile,
    LabelFileError,
    label_agreement,
    load_labels,
)
from research_tracker.models import PaperRecord
from tests.u4_summaries_integration.strategies import make_record

EXAMPLE = Path("tests/fixtures/eval/labels.example.json")


def write(tmp_path, data):
    path = tmp_path / "labels.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def entry(name, kind, **more):
    return {"filename": name, "kind": kind, **more}


def file_with(*papers, question="What is studied?"):
    return {"question": question, "papers": list(papers)}


def test_the_committed_example_is_valid():
    labels = load_labels(EXAMPLE)
    assert [item.kind for item in labels.papers] == [
        "new_angle",
        "adds_to",
        "redundant",
        "not_relevant",
    ]


def test_a_valid_file_loads(tmp_path):
    data = file_with(
        entry("a.pdf", "new_angle"),
        entry("b.pdf", "adds_to", relationship="contradicts", with_filename="a.pdf"),
        entry("c.pdf", "redundant", with_filename="b.pdf", note="same data"),
    )
    labels = load_labels(write(tmp_path, data))
    assert labels.papers[1].relationship == "contradicts"
    assert labels.papers[2].note == "same data"


@pytest.mark.parametrize(
    ("data", "words"),
    [
        (file_with(), "1 to 10"),
        (file_with(*[entry(f"{n}.pdf", "new_angle") for n in range(11)]), "1 to 10"),
        (file_with(entry("a.pdf", "new_angle"), question="  "), "question"),
        (file_with(entry("a.txt", "new_angle")), "paper 1 (a.txt)"),
        (
            file_with(entry("a.pdf", "new_angle"), entry("a.pdf", "not_relevant")),
            "twice",
        ),
        (file_with(entry("a.pdf", "new_angle", relationship="agrees")), "relationship"),
        (
            file_with(entry("a.pdf", "not_relevant", with_filename="b.pdf")),
            "with_filename",
        ),
        (file_with(entry("a.pdf", "adds_to", with_filename="b.pdf")), "earlier paper"),
        (file_with(entry("a.pdf", "redundant")), "needs with_filename"),
        (file_with(entry("a.pdf", "maybe")), "kind"),
        (file_with(entry("a.pdf", "new_angle", section="X")), "section"),
        (file_with(entry("a.pdf", "adds_to", relationship="sort of")), "relationship"),
    ],
)
def test_bad_files_are_refused_with_a_plain_message(tmp_path, data, words):
    with pytest.raises(LabelFileError) as caught:
        load_labels(write(tmp_path, data))
    assert words in str(caught.value)
    assert "The label file" in str(caught.value)


def test_missing_and_unreadable_files(tmp_path):
    with pytest.raises(LabelFileError, match="does not exist"):
        load_labels(tmp_path / "none.json")
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(LabelFileError, match="cannot be read"):
        load_labels(path)


def labels_for(*kinds):
    items = []
    for number, kind in enumerate(kinds, start=1):
        extra = {}
        if kind == "redundant":
            extra["with_filename"] = "paper1.pdf"
        items.append(ExpectedLabel(filename=f"paper{number}.pdf", kind=kind, **extra))
    return items


def test_matching_looks_only_at_the_kind():
    labels = labels_for("new_angle", "adds_to", "not_relevant")
    papers = [
        make_record(1, "new_angle", 1),
        make_record(2, "adds_to", 1),
        make_record(3, "adds_to", 1),
    ]
    result = label_agreement(labels, papers)
    assert [row.match for row in result.rows] == [True, True, False]
    assert (result.matched, result.total) == (2, 3)
    assert result.rate == pytest.approx(2 / 3) and not result.meets_target


def test_the_target_is_eighty_percent_inclusive():
    labels = labels_for("new_angle", "adds_to", "adds_to", "adds_to", "not_relevant")
    papers = [make_record(n, "adds_to", 1) for n in range(1, 6)]
    papers[0] = make_record(1, "new_angle", 1)
    papers[4] = make_record(5, "not_relevant", None)
    result = label_agreement(labels, papers)
    assert result.rate == 1.0 and result.meets_target
    wrong = label_agreement(
        labels_for("new_angle", "adds_to", "adds_to", "adds_to", "adds_to"),
        [
            make_record(n, k, 1)
            for n, k in enumerate(
                ["new_angle", "adds_to", "adds_to", "adds_to", "not_relevant"], start=1
            )
        ],
    )
    assert wrong.rate == 0.8 and wrong.meets_target


def test_a_missing_paper_is_a_non_match():
    result = label_agreement(
        labels_for("new_angle", "adds_to"), [make_record(1, "new_angle", 1)]
    )
    assert result.rows[1].match is False and result.rows[1].actual_kind is None
    assert result.rows[1].notes == ["The paper was not saved."]


def test_relationship_and_redundant_target_differences_are_listed_not_scored():
    labels = [
        ExpectedLabel(filename="paper1.pdf", kind="new_angle"),
        ExpectedLabel(
            filename="paper2.pdf", kind="adds_to", relationship="contradicts"
        ),
        ExpectedLabel(
            filename="paper3.pdf", kind="redundant", with_filename="paper2.pdf"
        ),
    ]
    third = make_record(3, "redundant", 1)
    third.classification.redundant_with_paper_id = 1
    papers = [make_record(1, "new_angle", 1), make_record(2, "adds_to", 1), third]
    result = label_agreement(labels, papers)
    assert all(row.match for row in result.rows)
    assert result.rows[1].notes == [
        "relationship: expected contradicts, app said agrees"
    ]
    assert result.rows[2].notes == [
        "redundant target: expected paper2.pdf, app said paper1.pdf"
    ]


def test_empty_label_list_does_not_divide_by_zero():
    result = label_agreement([], [])
    assert result.total == 0 and result.rate == 0.0 and not result.meets_target


names = st.text(alphabet="abcdefgh", min_size=1, max_size=6).map(lambda s: s + ".pdf")


@st.composite
def label_files(draw):
    files = draw(st.lists(names, min_size=1, max_size=10, unique=True))
    entries = []
    for position, name in enumerate(files):
        kind = draw(
            st.sampled_from(["new_angle", "adds_to", "redundant", "not_relevant"])
        )
        extra = {}
        if kind == "adds_to" and draw(st.booleans()):
            extra["relationship"] = draw(
                st.sampled_from(["agrees", "contradicts", "extends", "unclear"])
            )
        if kind == "redundant" and position == 0:
            kind = "new_angle"
        if kind == "redundant":
            extra["with_filename"] = draw(st.sampled_from(files[:position]))
        if draw(st.booleans()):
            extra["note"] = draw(st.text(max_size=20))
        entries.append(ExpectedLabel(filename=name, kind=kind, **extra))
    return LabelFile(
        question=draw(
            st.text(min_size=1, max_size=30).filter(lambda s: bool(s.strip()))
        ),
        papers=entries,
    )


@hyp_settings(max_examples=100, deadline=None)
@given(label_files())
def test_label_file_round_trip(labels):
    again = LabelFile.model_validate_json(labels.model_dump_json())
    assert again == labels


@hyp_settings(max_examples=100, deadline=None)
@given(
    st.lists(
        st.sampled_from(["new_angle", "adds_to", "not_relevant"]),
        min_size=1,
        max_size=10,
    ),
    st.data(),
)
def test_agreement_rate_equals_matches_over_total(kinds, data):
    actual = []
    for number, kind in enumerate(kinds, start=1):
        shown = data.draw(st.sampled_from(["new_angle", "adds_to", "not_relevant"]))
        actual.append(make_record(number, shown, 1))
    result = label_agreement(labels_for(*kinds), actual)
    expected = sum(
        1 for want, paper in zip(kinds, actual) if paper.classification.kind == want
    )
    assert result.matched == expected and result.total == len(kinds)
    assert result.rate == expected / len(kinds)
    perfect = label_agreement(
        labels_for(*[p.classification.kind for p in actual]), actual
    )
    assert perfect.rate == 1.0 and perfect.meets_target
