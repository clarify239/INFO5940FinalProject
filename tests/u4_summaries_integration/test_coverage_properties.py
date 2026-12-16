import random
from hypothesis import given, settings
from hypothesis import strategies as st
from research_tracker.coverage import compute_coverage
from tests.u4_summaries_integration.strategies import worlds

SETTINGS = settings(max_examples=100, derandomize=False)


@SETTINGS
@given(worlds())
def test_section_counts_and_not_relevant_equal_the_total(world):
    papers, sections = world
    coverage = compute_coverage(papers, sections)
    not_relevant = 0
    for paper in papers:
        if paper.primary_section_id is None:
            not_relevant += 1
    assert sum(coverage.section_counts.values()) + not_relevant == coverage.total_count
    assert coverage.total_count == len(papers)


@SETTINGS
@given(worlds())
def test_redundant_papers_are_a_subset_of_the_sectioned_papers(world):
    papers, sections = world
    coverage = compute_coverage(papers, sections)
    placed = sum(coverage.section_counts.values())
    assert coverage.redundant_count <= placed <= coverage.total_count


@SETTINGS
@given(worlds())
def test_year_range_matches_a_plain_loop(world):
    papers, sections = world
    coverage = compute_coverage(papers, sections)
    known = []
    for paper in papers:
        if paper.card.year is not None:
            known.append(paper.card.year)
    assert coverage.unknown_year_count + len(known) == len(papers)
    assert coverage.earliest_year == (min(known) if known else None)
    assert coverage.latest_year == (max(known) if known else None)


@SETTINGS
@given(worlds(), st.randoms(use_true_random=False))
def test_paper_order_does_not_matter(world, rng: random.Random):
    papers, sections = world
    shuffled = list(papers)
    rng.shuffle(shuffled)
    assert compute_coverage(shuffled, sections) == compute_coverage(papers, sections)
