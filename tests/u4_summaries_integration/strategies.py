from research_tracker.coverage import compute_coverage
from hypothesis import strategies as st
from research_tracker.models import (
    Card,
    Classification,
    Finding,
    PaperRecord,
    PassageRef,
    Quote,
    Section,
    Tracker,
    TrackerView,
)

words = st.text(
    alphabet=st.characters(whitelist_categories=("Ll", "Lu", "Nd")),
    min_size=1,
    max_size=10,
)
lines = st.lists(words, min_size=1, max_size=6).map(" ".join)
years = st.one_of(st.none(), st.integers(1990, 2025))
KINDS = ["new_angle", "adds_to", "redundant", "not_relevant"]
QUOTE_STATUSES = ["verified", "not_found", "too_short"]


def reference(paper_id, number=1):
    return PassageRef(paper_id=paper_id, chunk_id=f"p{number}-c1", pdf_page=number)


def make_label(kind, section_id, paper_id, reason="Because it fits."):
    cites = [reference(paper_id)]
    if kind == "new_angle":
        return Classification(
            kind=kind, new_section_name="New section", reason=reason, citations=cites
        )
    if kind == "adds_to":
        return Classification(
            kind=kind,
            section_id=section_id,
            relationship="agrees",
            reason=reason,
            citations=cites,
        )
    if kind == "redundant":
        return Classification(
            kind=kind,
            section_id=section_id,
            redundant_with_paper_id=paper_id + 1000,
            reason=reason,
            citations=cites,
        )
    return Classification(kind=kind, reason=reason, citations=cites)


def make_card(
    year, title="A paper", quote_status="verified", quote_text="a quoted sentence here"
):
    ref = reference(1)
    return Card(
        title=title,
        authors=["Ada Smith"],
        year=year,
        methods="A survey.",
        limitations="Not stated in the paper",
        findings=[Finding(text="It found something.", passages=[ref])],
        quotes=[Quote(text=quote_text, pdf_page=1, status=quote_status)],
    )


def make_record(paper_id, kind, section_id, year=2020, **card_options):
    primary = None if kind == "not_relevant" else section_id
    return PaperRecord(
        paper_id=paper_id,
        display_name=f"Paper {paper_id}",
        original_filename=f"paper{paper_id}.pdf",
        card=make_card(year, **card_options),
        classification=make_label(kind, section_id, paper_id),
        primary_section_id=primary,
    )


def make_sections(count):
    sections = []
    for number in range(1, count + 1):
        sections.append(
            Section(
                section_id=number, name=f"Section {number}", summary=f"Sum {number}"
            )
        )
    return sections


@st.composite
def worlds(draw):
    section_count = draw(st.integers(1, 4))
    sections = make_sections(section_count)
    papers = []
    for paper_id in range(1, draw(st.integers(0, 10)) + 1):
        kind = draw(st.sampled_from(KINDS))
        section_id = draw(st.integers(1, section_count))
        status = draw(st.sampled_from(QUOTE_STATUSES))
        papers.append(
            make_record(
                paper_id,
                kind,
                section_id,
                draw(years),
                quote_status=status,
                quote_text=f"quote {paper_id} " + draw(lines),
            )
        )
    return papers, sections


def make_view(papers, sections, question="How does it work?", overview="An overview."):

    relevant = []
    other = []
    for paper in papers:
        if paper.primary_section_id is None:
            other.append(paper)
        else:
            relevant.append(paper)
    return TrackerView(
        tracker=Tracker(tracker_id=1, question=question, overview=overview),
        sections=sections,
        papers=relevant,
        not_relevant=other,
        coverage=compute_coverage(papers, sections),
        notices=[],
    )
