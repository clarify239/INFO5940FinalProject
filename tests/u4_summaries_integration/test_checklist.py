import pytest
from hypothesis import given, settings as hyp_settings
from hypothesis import strategies as st
from research_tracker.evaluate.checklist import (
    check_base_url,
    entries_of,
    score_checklist,
    write_checklist,
)
from tests.u4_summaries_integration.support import fill_store, new_store


@pytest.fixture
def filled(tmp_path):
    store = new_store(tmp_path)
    fill_store(store)
    return store


def mark(path, marks):
    """apply one mark per entry: found, not found, blank or both."""
    out = []
    index = -1
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("### "):
            index += 1
        choice = marks[index] if 0 <= index < len(marks) else "blank"
        if line == "- [ ] found" and choice in ("found", "both"):
            line = "- [x] found"
        if line == "- [ ] not found" and choice in ("not found", "both"):
            line = "- [X] not found"
        out.append(line)
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def test_only_verified_quotes_are_listed_with_a_link_to_the_page(filled, tmp_path):
    filled._papers[2].card.quotes[0].status = "not_found"
    path = tmp_path / "list.md"
    count = write_checklist(filled, 1, path)
    text = path.read_text(encoding="utf-8")
    assert count == 3 and text.count("- [ ] found") == 3
    assert "(paper 2)" not in text
    assert "[PDF page 2](http://127.0.0.1:8000/papers/1/pdf#page=2)" in text
    assert "<!-- quote 1:0 -->" in text and "<!-- quote 2:0 -->" not in text
    assert 'Quote: "Students who reviewed their notes weekly' in text
    assert "RESEARCH_TRACKER_DATA_DIR=eval-data" in text


def test_a_custom_loopback_address_is_used(filled, tmp_path):
    path = tmp_path / "list.md"
    write_checklist(filled, 1, path, "http://localhost:9000/")
    assert "(http://localhost:9000/papers/1/pdf#page=2)" in path.read_text(
        encoding="utf-8"
    )


@pytest.mark.parametrize(
    "url", ["http://example.com", "https://127.0.0.1:8000", "ftp://localhost"]
)
def test_links_must_point_at_this_laptop(url):
    with pytest.raises(ValueError, match="localhost"):
        check_base_url(url)


def test_a_fresh_checklist_is_all_unmarked(filled, tmp_path):
    path = tmp_path / "list.md"
    write_checklist(filled, 1, path)
    result = score_checklist(path)
    assert (result.found, result.not_found, result.unmarked) == (0, 0, 4)
    assert result.total == 4 and not result.complete


def test_all_found_completes_sc2(filled, tmp_path):
    path = tmp_path / "list.md"
    write_checklist(filled, 1, path)
    mark(path, ["found"] * 4)
    result = score_checklist(path)
    assert result.found == 4 and result.complete


def test_one_not_found_blocks_completion(filled, tmp_path):
    path = tmp_path / "list.md"
    write_checklist(filled, 1, path)
    mark(path, ["found", "not found", "found", "found"])
    result = score_checklist(path)
    assert (result.found, result.not_found) == (3, 1) and not result.complete


def test_both_boxes_or_none_count_as_unmarked_never_found(filled, tmp_path):
    path = tmp_path / "list.md"
    write_checklist(filled, 1, path)
    mark(path, ["both", "blank", "found", "found"])
    result = score_checklist(path)
    assert (result.found, result.unmarked) == (2, 2) and not result.complete


def test_an_entry_without_a_marker_is_reported(filled, tmp_path):
    path = tmp_path / "list.md"
    write_checklist(filled, 1, path)
    with path.open("a", encoding="utf-8") as handle:
        handle.write("### 9. Added by hand\n- [x] found\n")
    mark(path, ["found"] * 4)
    result = score_checklist(path)
    assert result.unrecognized == 1 and result.total == 5 and not result.complete


def test_no_verified_quotes_is_never_complete(tmp_path):
    store = new_store(tmp_path)
    path = tmp_path / "list.md"
    assert write_checklist(store, 1, path) == 0
    result = score_checklist(path)
    assert result.total == 0 and not result.complete


def test_entries_are_split_at_their_headings():
    text = "intro\n### 1. A\nx\n### 2. B\ny\n"
    assert entries_of(text) == [["### 1. A", "x"], ["### 2. B", "y"]]


@hyp_settings(max_examples=60, deadline=None)
@given(
    st.lists(
        st.sampled_from(["found", "not found", "blank", "both"]), min_size=4, max_size=4
    )
)
def test_marks_written_then_scored_give_the_counts_of_those_marks(
    tmp_path_factory, marks
):
    folder = tmp_path_factory.mktemp("check")
    store = new_store(folder)
    fill_store(store)
    path = folder / "list.md"
    write_checklist(store, 1, path)
    mark(path, marks)
    result = score_checklist(path)
    assert result.found == marks.count("found")
    assert result.not_found == marks.count("not found")
    assert result.unmarked == marks.count("blank") + marks.count("both")
    assert result.total == 4
    assert result.complete == (marks.count("found") == 4)
