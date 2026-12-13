import pytest

from research_tracker.indexer import InMemoryPassages, chunk_pages
from research_tracker.vectors import check_vector


def test_ranking_and_new_identity(config):
    chunks = chunk_pages(["First source", "Second source"], config)
    search = InMemoryPassages(chunks, [[0.0, 1.0], [1.0, 0.0]], display_name="Source")
    result = search.search([1.0, 0.0], 1)
    assert result[0].pdf_page == 2 and result[0].paper_id == "NEW"
    assert result[0].display_name == "Source"


def test_tie_breaking(config):
    chunks = chunk_pages(["First", "Second"], config)
    search = InMemoryPassages(chunks, [[1.0, 0.0], [1.0, 0.0]])
    assert [p.chunk_id for p in search.search([1.0, 0.0], 2)] == ["p1-c1", "p2-c1"]


@pytest.mark.parametrize("vector", [[], [0.0], [float("nan")], [float("inf")]])
def test_invalid_vector(vector):
    with pytest.raises(ValueError):
        check_vector(vector)


def test_dimension_mismatch(config):
    chunks = chunk_pages(["First"], config)
    search = InMemoryPassages(chunks, [[1.0, 0.0]])
    with pytest.raises(ValueError):
        search.search([1.0], 1)


def test_search_limit(config):
    chunks = chunk_pages(["source"] * 12, config)
    search = InMemoryPassages(chunks, [[1.0, 0.0]] * 12)
    assert len(search.search([1.0, 0.0], 100)) == 10
    with pytest.raises(ValueError):
        search.search([1.0, 0.0], 0)
    assert InMemoryPassages([], []).search([1.0], 1) == []
