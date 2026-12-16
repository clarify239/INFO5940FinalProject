from hypothesis import given, settings, strategies as st
from research_tracker.models import Tracker
from research_tracker.storage import rules
from tests.u5_interface_persistence.strategies import any_text, tagged_papers, worlds

SETTINGS = settings(max_examples=100, derandomize=False)


@SETTINGS
@given(any_text)
def test_clean_filename_is_idempotent_and_safe(raw):
    name = rules.clean_filename(raw)
    assert rules.clean_filename(name) == name
    assert 1 <= len(name) <= rules.FILENAME_CHARS
    assert "/" not in name and "\\" not in name
    assert not rules.CONTROL.search(name)
    assert name == name.strip()


@SETTINGS
@given(any_text)
def test_clean_question_is_idempotent(raw):
    question = rules.clean_question(raw)
    assert rules.clean_question(question) == question
    assert not rules.CONTROL.search(question)


@SETTINGS
@given(worlds())
def test_tracker_view_places_every_paper_exactly_once(world):
    papers, sections = world
    view = rules.build_tracker_view(
        Tracker(tracker_id=1, question="Q?"), sections, papers, []
    )
    placed = [paper.paper_id for paper in view.papers + view.not_relevant]
    assert sorted(placed) == sorted(paper.paper_id for paper in papers)
    assert len(placed) == len(set(placed))
    assert all(paper.primary_section_id is not None for paper in view.papers)
    assert all(paper.primary_section_id is None for paper in view.not_relevant)


@SETTINGS
@given(tagged_papers(), st.integers(1, 20))
def test_citation_tag_always_ends_with_the_pdf_page(paper, page):
    tag = rules.citation_tag(paper, page)
    assert tag.startswith("(") and tag.endswith(f", PDF p. {page})")
    assert len(tag) > len(f"(, PDF p. {page})")
