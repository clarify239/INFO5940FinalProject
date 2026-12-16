import re
from hypothesis import given, settings as hyp_settings
from research_tracker.export import cited_passages, render_markdown
from research_tracker.models import Passage
from tests.u4_summaries_integration.strategies import make_view, worlds

SETTINGS = hyp_settings(max_examples=100, deadline=None)
NUMBER = re.compile(r"\[(\d+)\]")


def passages_for(view):
    found = {}
    for ref in cited_passages(view):
        found[(ref.paper_id, ref.chunk_id)] = Passage(
            paper_id=ref.paper_id,
            chunk_id=ref.chunk_id,
            pdf_page=ref.pdf_page,
            display_name=f"Paper {ref.paper_id}",
            text=f"text of {ref.paper_id} {ref.chunk_id}",
        )
    return found


def split(text):
    body, _, notes = text.partition("## Footnotes\n")
    return body, [row for row in notes.splitlines() if row.startswith("[")]


@SETTINGS
@given(worlds())
def test_footnotes_are_numbered_without_gaps_and_every_mark_has_a_line(world):
    papers, sections = world
    view = make_view(papers, sections)
    body, notes = split(render_markdown(view, passages_for(view)))
    numbers = [int(NUMBER.match(row).group(1)) for row in notes]
    assert numbers == list(range(1, len(notes) + 1))
    used = {int(value) for value in NUMBER.findall(body)}
    assert used == set(numbers)
    first_use = []
    for value in NUMBER.findall(body):
        if int(value) not in first_use:
            first_use.append(int(value))
    assert first_use == numbers


@SETTINGS
@given(worlds())
def test_every_quote_appears_in_a_footnote_as_stored(world):
    papers, sections = world
    view = make_view(papers, sections)
    _, notes = split(render_markdown(view, passages_for(view)))
    for paper in view.papers + view.not_relevant:
        for quote in paper.card.quotes:
            expected = f'{paper.display_name}, PDF p. {quote.pdf_page}: "{quote.text}"'
            matches = [row for row in notes if expected in row]
            assert len(matches) == 1
            assert ("Not verified" in matches[0]) == (quote.status != "verified")


@SETTINGS
@given(worlds())
def test_rendering_is_deterministic(world):
    papers, sections = world
    view = make_view(papers, sections)
    passages = passages_for(view)
    assert render_markdown(view, passages) == render_markdown(view, passages)


@SETTINGS
@given(worlds())
def test_cited_passages_match_the_passage_footnotes(world):
    papers, sections = world
    view = make_view(papers, sections)
    refs = cited_passages(view)
    keys = [(ref.paper_id, ref.chunk_id) for ref in refs]
    assert len(keys) == len(set(keys))
    _, notes = split(render_markdown(view, passages_for(view)))
    quote_count = len(papers)
    assert len(notes) == len(refs) + quote_count
    for ref in refs:
        text = f'PDF p. {ref.pdf_page}: "text of {ref.paper_id} {ref.chunk_id}"'
        assert len([row for row in notes if text in row]) == 1
