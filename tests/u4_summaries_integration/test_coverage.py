import pytest
from research_tracker.coverage import compute_coverage
from tests.u4_summaries_integration.strategies import make_record, make_sections


def test_empty_tracker():
    coverage = compute_coverage([], [])
    assert coverage.total_count == 0
    assert coverage.section_counts == {}
    assert coverage.earliest_year is None and coverage.latest_year is None
    assert coverage.unknown_year_count == 0 and coverage.redundant_count == 0


def test_sections_without_papers_show_zero():
    coverage = compute_coverage([], make_sections(2))
    assert coverage.section_counts == {1: 0, 2: 0}


def test_only_not_relevant_papers_count_in_the_total_only():
    papers = [
        make_record(1, "not_relevant", None, 2019),
        make_record(2, "not_relevant", None, 2021),
    ]
    coverage = compute_coverage(papers, [])
    assert coverage.total_count == 2
    assert coverage.section_counts == {}
    assert (coverage.earliest_year, coverage.latest_year) == (2019, 2021)


def test_redundant_papers_count_in_their_section_and_separately():
    papers = [
        make_record(1, "new_angle", 1),
        make_record(2, "adds_to", 1),
        make_record(3, "redundant", 1),
        make_record(4, "redundant", 2),
    ]
    coverage = compute_coverage(papers, make_sections(2))
    assert coverage.section_counts == {1: 3, 2: 1}
    assert coverage.redundant_count == 2
    assert coverage.total_count == 4


def test_unknown_years_are_counted_apart():
    papers = [
        make_record(1, "new_angle", 1, year=None),
        make_record(2, "adds_to", 1, year=2010),
        make_record(3, "not_relevant", None, year=None),
    ]
    coverage = compute_coverage(papers, make_sections(1))
    assert coverage.unknown_year_count == 2
    assert coverage.earliest_year == coverage.latest_year == 2010


def test_no_known_years_gives_no_range():
    coverage = compute_coverage(
        [make_record(1, "new_angle", 1, year=None)], make_sections(1)
    )
    assert coverage.earliest_year is None and coverage.latest_year is None
    assert coverage.unknown_year_count == 1


def test_not_relevant_years_are_in_the_range():
    papers = [
        make_record(1, "new_angle", 1, year=2015),
        make_record(2, "not_relevant", None, year=1999),
    ]
    coverage = compute_coverage(papers, make_sections(1))
    assert coverage.earliest_year == 1999 and coverage.latest_year == 2015


def test_unknown_section_is_a_data_error():
    with pytest.raises(ValueError):
        compute_coverage([make_record(1, "new_angle", 7)], make_sections(1))
