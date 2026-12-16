import pytest
from research_tracker.models import (
    Classification,
    Notice,
    Passage,
    PassageRef,
    Section,
    Tracker,
    TrackerUpdate,
)
from research_tracker.storage import rules
from tests.u5_interface_persistence.strategies import make_record, make_sections


def sections_by_id(count):
    return {section.section_id: section for section in make_sections(count)}


def new_angle(name="Sleep"):
    ref = PassageRef(paper_id="NEW", chunk_id="p1-c1", pdf_page=1)
    return Classification(
        kind="new_angle", new_section_name=name, reason="New.", citations=[ref]
    )


def addition(section_id, related=()):
    ref = PassageRef(paper_id="NEW", chunk_id="p1-c1", pdf_page=1)
    return Classification(
        kind="adds_to",
        section_id=section_id,
        relationship="agrees",
        related_section_ids=list(related),
        reason="Adds.",
        citations=[ref],
    )


def redundant(section_id, target):
    ref = PassageRef(paper_id="NEW", chunk_id="p1-c1", pdf_page=1)
    return Classification(
        kind="redundant",
        section_id=section_id,
        redundant_with_paper_id=target,
        reason="Same.",
        citations=[ref],
    )


def unrelated():
    ref = PassageRef(paper_id="NEW", chunk_id="p1-c1", pdf_page=1)
    return Classification(kind="not_relevant", reason="Off topic.", citations=[ref])


# placement


def test_new_angle_starts_the_next_section():
    sections = sections_by_id(2)
    update = TrackerUpdate(new_section="Sleep", section_summary="S.", overview="O.")
    assert rules.place(new_angle(), update, sections) == 3
    assert sections[3] == Section(section_id=3, name="Sleep", summary="S.")


def test_new_angle_starts_section_one_in_an_empty_tracker():
    sections = {}
    update = TrackerUpdate(new_section="Sleep", section_summary="S.", overview="O.")
    assert rules.place(new_angle(), update, sections) == 1


@pytest.mark.parametrize(
    "update",
    [
        TrackerUpdate(new_section="Other", overview="O."),
        TrackerUpdate(new_section=None, updated_section_id=1, overview="O."),
    ],
)
def test_new_angle_rejects_an_update_that_does_not_match(update):
    with pytest.raises(ValueError):
        rules.place(new_angle(), update, sections_by_id(1))


def test_addition_rewrites_only_the_summary():
    sections = sections_by_id(2)
    update = TrackerUpdate(updated_section_id=2, section_summary="New.", overview="O.")
    assert rules.place(addition(2), update, sections) == 2
    assert sections[2].name == "Section 2" and sections[2].summary == "New."
    assert sections[1].summary == "Sum 1"


@pytest.mark.parametrize(
    "label, update",
    [
        (addition(9), TrackerUpdate(updated_section_id=9, overview="O.")),
        (addition(1), TrackerUpdate(updated_section_id=2, overview="O.")),
        (addition(1), TrackerUpdate(new_section="Sleep", overview="O.")),
    ],
)
def test_addition_rejects_unknown_or_mismatched_sections(label, update):
    with pytest.raises(ValueError):
        rules.place(label, update, sections_by_id(2))


def test_not_relevant_paper_has_no_section_and_changes_none():
    sections = sections_by_id(1)
    assert rules.place(unrelated(), TrackerUpdate(overview="O."), sections) is None
    assert sections == sections_by_id(1)
    with pytest.raises(ValueError):
        rules.place(
            unrelated(), TrackerUpdate(updated_section_id=1, overview="O."), sections
        )


# targets


def test_secondary_sections_must_exist():
    rules.check_targets(addition(1, related=[2]), 1, sections_by_id(2), {})
    with pytest.raises(ValueError):
        rules.check_targets(addition(1, related=[3]), 1, sections_by_id(2), {})


def test_redundant_target_must_be_saved_in_the_same_section():
    papers = {1: make_record(1, "adds_to", 1), 2: make_record(2, "adds_to", 2)}
    rules.check_targets(redundant(1, 1), 1, sections_by_id(2), papers)
    for target in (2, 7):
        with pytest.raises(ValueError):
            rules.check_targets(redundant(1, target), 1, sections_by_id(2), papers)


# citations


def chunk_map():
    from research_tracker.models import Chunk

    chunk = Chunk(
        chunk_id="p1-c1", pdf_page=1, text="abc", start_offset=0, end_offset=3
    )
    return {"p1-c1": chunk}


def lookup_for(papers):
    def get_passage(paper_id, chunk_id):
        if paper_id not in papers or chunk_id != "p1-c1":
            return None
        return Passage(
            paper_id=paper_id,
            chunk_id=chunk_id,
            pdf_page=1,
            display_name=papers[paper_id].display_name,
            text="saved text",
        )

    return get_passage


def test_new_reference_becomes_the_new_paper_id():
    ref = PassageRef(paper_id="NEW", chunk_id="p1-c1", pdf_page=1)
    resolved = rules.resolve_ref(ref, 5, chunk_map(), lookup_for({}), {})
    assert resolved.paper_id == 5


@pytest.mark.parametrize("chunk_id, page", [("p9-c9", 1), ("p1-c1", 2)])
def test_new_reference_must_match_a_chunk_and_its_page(chunk_id, page):
    ref = PassageRef(paper_id="NEW", chunk_id=chunk_id, pdf_page=page)
    with pytest.raises(ValueError):
        rules.resolve_ref(ref, 5, chunk_map(), lookup_for({}), {})


def test_saved_reference_must_be_committed_relevant_evidence():
    papers = {1: make_record(1, "adds_to", 1), 2: make_record(2, "not_relevant", 1)}
    lookup = lookup_for(papers)
    ok = PassageRef(paper_id=1, chunk_id="p1-c1", pdf_page=1)
    assert rules.resolve_ref(ok, 5, chunk_map(), lookup, papers) == ok
    bad = [
        PassageRef(paper_id=2, chunk_id="p1-c1", pdf_page=1),
        PassageRef(paper_id=1, chunk_id="p1-c1", pdf_page=2),
        PassageRef(paper_id=3, chunk_id="p1-c1", pdf_page=1),
    ]
    for ref in bad:
        with pytest.raises(ValueError):
            rules.resolve_ref(ref, 5, chunk_map(), lookup, papers)


# names and views


def test_display_name_falls_back_to_the_filename():
    card = make_record(1, "adds_to", 1).card
    assert rules.display_name(card, "a.pdf") == "A paper"
    untitled = card.model_copy(update={"title": None})
    assert rules.display_name(untitled, "a.pdf") == "a.pdf"


def test_tracker_view_orders_and_splits_papers():
    papers = [
        make_record(3, "adds_to", 1),
        make_record(1, "not_relevant", 1),
        make_record(2, "new_angle", 2),
    ]
    sections = list(reversed(make_sections(2)))
    notice = Notice(notice_id=4, original_filename="x.pdf")
    view = rules.build_tracker_view(
        Tracker(tracker_id=1, question="Q?"), sections, papers, [notice]
    )
    assert [section.section_id for section in view.sections] == [1, 2]
    assert [paper.paper_id for paper in view.papers] == [2, 3]
    assert [paper.paper_id for paper in view.not_relevant] == [1]
    assert view.coverage.total_count == 3
    assert view.notices == [notice]


# cleaning


@pytest.mark.parametrize(
    "raw, cleaned",
    [
        ("paper.pdf", "paper.pdf"),
        ("C:\\fakepath\\paper.pdf", "paper.pdf"),
        ("folder/sub/paper.pdf", "paper.pdf"),
        ("  my\npaper\t.pdf  ", "my paper .pdf"),
        ("", "upload.pdf"),
        ("   ", "upload.pdf"),
        ("C:\\fakepath\\", "upload.pdf"),
        ("\x00\x1f", "upload.pdf"),
    ],
)
def test_clean_filename(raw, cleaned):
    assert rules.clean_filename(raw) == cleaned


def test_clean_filename_keeps_200_characters():
    assert rules.clean_filename("a" * 300 + ".pdf") == "a" * 200


def test_clean_question_trims_and_replaces_line_breaks():
    assert rules.clean_question("  How does\nsleep work?\t") == "How does sleep work?"
    assert rules.clean_question(" \n ") == ""


# citation tags


def tagged(authors, year=2021, title="A long enough paper title"):
    record = make_record(1, "adds_to", 1)
    card = record.card.model_copy(update={"authors": authors, "year": year})
    return record.model_copy(update={"card": card, "display_name": title})


@pytest.mark.parametrize(
    "authors, tag",
    [
        (["Ada Smith"], "(Smith 2021, PDF p. 4)"),
        (["Smith, Ada"], "(Smith 2021, PDF p. 4)"),
        (["Martin Luther King Jr."], "(King 2021, PDF p. 4)"),
        (["Henry Ford III"], "(Ford 2021, PDF p. 4)"),
        (["Ada Smith et al."], "(Smith 2021, PDF p. 4)"),
        (["Ada  Smith", "Bo Li"], "(Smith 2021, PDF p. 4)"),
    ],
)
def test_tag_uses_the_first_author_surname_and_year(authors, tag):
    assert rules.citation_tag(tagged(authors), 4) == tag


def test_tag_falls_back_to_the_display_name():
    assert rules.citation_tag(tagged(None), 2) == (
        "(A long enough paper title, PDF p. 2)"
    )
    assert rules.citation_tag(tagged(["Ada Smith"], year=None), 2) == (
        "(A long enough paper title, PDF p. 2)"
    )


def test_tag_shortens_a_long_display_name():
    tag = rules.citation_tag(tagged(None, title="word " * 20), 3)
    name = tag[1 : -len(", PDF p. 3)")]
    assert len(name) <= 40 and name.endswith("\u2026")
