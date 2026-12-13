import subprocess
import sys

import pytest

from research_tracker.storage.passages import PassageIndex
from research_tracker.indexer import chunk_pages


@pytest.fixture
def index(tmp_path):
    return PassageIndex(tmp_path / "index")


def add(index, config, paper_id=1, vector=None):
    chunks = chunk_pages(["Source passage"], config)
    value = vector or [1.0, 0.0]
    index.add_paper(paper_id, chunks, [value], value, display_name=f"Title {paper_id}")


def test_paper_filter(index, config):
    add(index, config, 1, [1.0, 0.0])
    add(index, config, 2, [0.0, 1.0])
    result = index.search([1.0, 0.0], {2}, 10)
    assert len(result) == 1 and result[0].paper_id == 2
    assert index.similar_paper_ids([1.0, 0.0], {2}, 10) == [2]
    assert index.search([1.0, 0.0], set(), 10) == []
    assert index.search([1.0, 0.0], {999}, 10) == []


def test_exact_lookup(index, config):
    add(index, config, 1)
    add(index, config, 2)
    first = index.get_passage(1, "p1-c1")
    second = index.get_passage(2, "p1-c1")
    assert first.paper_id == 1 and second.paper_id == 2
    assert first.display_name == "Title 1" and second.display_name == "Title 2"
    assert first.text == "Source passage"
    assert index.get_passage(3, "p1-c1") is None


def test_reopen_in_new_process(tmp_path, config):
    path = tmp_path / "persistent-index"
    index = PassageIndex(path)
    add(index, config)
    program = """from pathlib import Path
import sys
from research_tracker.storage.passages import PassageIndex
index = PassageIndex(Path(sys.argv[1]))
assert index.get_passage(1, 'p1-c1').text == 'Source passage'
assert index.similar_paper_ids([1.0, 0.0], {1}, 1) == [1]
"""
    result = subprocess.run(
        [sys.executable, "-c", program, str(path)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr


def test_delete_is_repeatable(index, config):
    add(index, config)
    index.delete_paper(1)
    index.delete_paper(1)
    assert index.search([1.0, 0.0], {1}, 10) == []
    assert index.similar_paper_ids([1.0, 0.0], {1}, 10) == []
    assert index.get_passage(1, "p1-c1") is None


def test_no_automatic_embeddings(index):
    for collection in [index._passages, index._cards]:
        with pytest.raises(RuntimeError, match="Automatic embeddings"):
            collection.add(ids=["bad"], documents=["No vector supplied"])
        with pytest.raises(RuntimeError, match="Automatic embeddings"):
            collection.query(query_texts=["No vector supplied"])
    assert index._client.get_settings().anonymized_telemetry is False


def test_preflight_is_read_only(index, config):
    add(index, config)
    chunks = chunk_pages(["Second source"], config)
    with pytest.raises(ValueError):
        index.add_paper(2, chunks, [[1.0]], [1.0])
    assert index.get_passage(2, "p1-c1") is None
    assert index.similar_paper_ids([1.0, 0.0], {1, 2}, 10) == [1]


def test_duplicate_does_not_overwrite(index, config):
    add(index, config)
    before = index.get_passage(1, "p1-c1")
    with pytest.raises(ValueError):
        add(index, config)
    assert index.get_passage(1, "p1-c1") == before


@pytest.mark.parametrize("count", [0, -1, True])
def test_bad_query_count(index, count):
    with pytest.raises(ValueError):
        index.search([1.0, 0.0], set(), count)


def test_staged_entries_need_allowlist(index, config):
    add(index, config)
    assert index.search([1.0, 0.0], set(), 5) == []
    assert index.search([1.0, 0.0], {1}, 5)[0].paper_id == 1
