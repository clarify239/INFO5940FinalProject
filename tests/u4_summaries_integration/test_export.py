import pytest
from research_tracker.export import (
    NO_PASSAGE,
    SCOPE_NOTE,
    cited_passages,
    render_markdown,
)
from research_tracker.models import (
    Card,
    Classification,
    Finding,
    PaperRecord,
    Passage,
    PassageRef,
    Quote,
    Section,
)
from research_tracker.quotes import NO_VERIFIED_NOTE
from tests.u4_summaries_integration.strategies import (
    make_card,
    make_record,
    make_sections,
    make_view,
    reference,
)


def passage(paper_id, chunk="p1-c1", page=1, text="The passage text."):
    return Passage(
        paper_id=paper_id,
        chunk_id=chunk,
        pdf_page=page,
        display_name=f"Paper {paper_id}",
        text=text,
    )


def mapping(*items):
    return {(item.paper_id, item.chunk_id): item for item in items}


def simple_view():
    papers = [
        make_record(1, "new_angle", 1),
        make_record(2, "adds_to", 1),
        make_record(3, "not_relevant", None, year=None),
    ]
    return make_view(papers, make_sections(2), overview="Everything agrees.")


def test_empty_tracker():
    text = render_markdown(make_view([], [], question="Q?", overview=""), {})
    assert text.startswith("# Q?\n")
    assert SCOPE_NOTE in text and "No overview yet." in text
    assert "- Total papers: 0" in text and "- Publication years: not known" in text
    assert "## Footnotes\n\nNone.\n" in text
    assert text.count("None.") == 2


def test_layout_order():
    text = render_markdown(simple_view(), {})
    order = [
        "# How does it work?",
        SCOPE_NOTE,
        "## Overview",
        "## Coverage",
        "## Sections",
        "### Section 1 (2 papers)",
        "### Section 2 (0 papers)",
        "## Not relevant or relevance unclear",
        "## Footnotes",
    ]
    positions = [text.index(item) for item in order]
    assert positions == sorted(positions)
    assert text.index("#### Paper 1") < text.index("#### Paper 2")
    assert text.index("#### Paper 3") > text.index("## Not relevant")


def test_fixed_coverage_lines():
    text = render_markdown(simple_view(), {})
    assert (
        "- Total papers: 3\n- Redundant papers: 0\n- Publication years: 2020 to 2020\n"
        "- Papers with unknown year: 1\n- Papers per section:\n  - Section 1: 2\n"
        "  - Section 2: 0\n"
    ) in text


def test_empty_section_shows_no_papers_text():
    text = render_markdown(simple_view(), {})
    assert "### Section 2 (0 papers)\n\nSum 2\n" in text
    assert "(1 paper)" not in text


def test_not_relevant_group_shows_the_reason():
    text = render_markdown(simple_view(), {})
    group = text[text.index("## Not relevant") :]
    assert "- Label: Not relevant or relevance unclear" in group
    assert "- Reason: Because it fits." in group


def test_label_lines():
    papers = [
        make_record(1, "new_angle", 1),
        make_record(2, "adds_to", 1),
        make_record(3, "redundant", 1),
    ]
    papers[2].classification.redundant_with_paper_id = 1
    text = render_markdown(make_view(papers, make_sections(1)), {})
    assert "- Label: New angle (started this section)" in text
    assert "- Label: Adds to Section 1 (agrees)" in text
    assert "- Label: Redundant with Paper 1" in text


def test_related_sections_are_listed_by_name():
    record = make_record(1, "adds_to", 1)
    record.classification.related_section_ids = [2]
    text = render_markdown(make_view([record], make_sections(2)), {})
    assert "- Related sections: Section 2" in text


def test_quote_statuses_are_marked_in_the_card_and_the_footnote():
    verified = make_record(1, "new_angle", 1, quote_status="verified")
    missing = make_record(2, "adds_to", 1, quote_status="not_found")
    short = make_record(3, "adds_to", 1, quote_status="too_short")
    view = make_view([verified, missing, short], make_sections(1))
    text = render_markdown(view, {})
    assert text.count("Not verified") == 4
    assert "Not verified: not found on PDF page 1 of Paper 2" in text
    assert "Not verified: quote too short to locate reliably" in text
    card = text[text.index("#### Paper 1") : text.index("#### Paper 2")]
    assert "Not verified" not in card
    footnotes = text[text.index("## Footnotes") :]
    assert footnotes.count("Not verified") == 2


def test_card_note_when_no_quote_is_verified():
    record = make_record(1, "new_angle", 1, quote_status="not_found")
    text = render_markdown(make_view([record], make_sections(1)), {})
    assert f"- Note: {NO_VERIFIED_NOTE}" in text
    good = render_markdown(
        make_view([make_record(1, "new_angle", 1)], make_sections(1)), {}
    )
    assert "- Note:" not in good


def test_passage_text_comes_from_the_mapping_and_is_cut():
    long_text = "word " * 300
    view = simple_view()
    text = render_markdown(view, mapping(passage(1, text=long_text), passage(2)))
    line = [row for row in text.splitlines() if row.startswith("[1] ")][0]
    assert line.startswith('[1] Paper 1, PDF p. 1: "word word')
    assert line.endswith('..."')
    assert len(line) < 700


def test_missing_passage_text_is_said_plainly():
    text = render_markdown(simple_view(), {})
    assert f'PDF p. 1: "{NO_PASSAGE}"' in text


def test_a_reused_passage_keeps_its_number():
    first = make_record(1, "new_angle", 1)
    second = make_record(2, "adds_to", 1)
    second.card.findings[0].passages = [reference(1)]
    second.classification.citations = [reference(1)]
    text = render_markdown(make_view([first, second], make_sections(1)), {})
    footnotes = text[text.index("## Footnotes") :]
    assert footnotes.count("Paper 1, PDF p. 1") == 2  # one passage and one quote


def test_line_breaks_cannot_start_headings():
    record = make_record(1, "new_angle", 1)
    record.classification.reason = "Fine.\n# Fake heading\n- fake item"
    text = render_markdown(make_view([record], make_sections(1)), {})
    assert "\n# Fake heading" not in text
    assert "- Reason: Fine. # Fake heading - fake item" in text


def test_the_new_paper_cannot_be_cited():
    record = make_record(1, "new_angle", 1)
    record.classification.citations = [
        PassageRef(paper_id="NEW", chunk_id="p1-c1", pdf_page=1)
    ]
    view = make_view([record], make_sections(1))
    with pytest.raises(ValueError):
        render_markdown(view, {})
    with pytest.raises(ValueError):
        cited_passages(view)


def test_cited_passages_lists_passages_not_quotes_without_duplicates():
    view = simple_view()
    refs = cited_passages(view)
    assert [(ref.paper_id, ref.chunk_id) for ref in refs] == [
        (1, "p1-c1"),
        (2, "p1-c1"),
        (3, "p1-c1"),
    ]
    assert len(refs) == len(set((ref.paper_id, ref.chunk_id) for ref in refs))


def test_unknown_section_and_target_names_fall_back():
    record = make_record(1, "adds_to", 5)
    record.primary_section_id = 1
    text = render_markdown(make_view([record], make_sections(1)), {})
    assert "- Label: Adds to section 5 (agrees)" in text


def test_missing_title_authors_and_year_say_unavailable():
    record = make_record(1, "new_angle", 1, year=None)
    record.card = Card(
        title=None,
        authors=None,
        year=None,
        methods="m",
        limitations="l",
        findings=[],
        no_findings_reason="Nothing relevant.",
        quotes=[Quote(text="q", pdf_page=1, status="verified")],
    )
    text = render_markdown(make_view([record], make_sections(1)), {})
    assert "- Title: unavailable" in text and "- Authors: unavailable" in text
    assert "- Year: unavailable" in text
    assert "- Findings: none. Nothing relevant." in text
