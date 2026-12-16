import pytest
from research_tracker.evaluate.checks import count_check, stored_quote_check
from tests.u4_summaries_integration.support import fill_store, new_store


@pytest.fixture
def filled(tmp_path):
    store = new_store(tmp_path)
    fill_store(store)
    return store, store.write_tracker_md(1)


def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_counts_that_match_pass(filled):
    store, md = filled
    result = count_check(store, 1, md)
    assert result.ok
    names = [check.name for check in result.checks]
    assert names[:4] == [
        "Total papers",
        "Redundant papers",
        "Publication years",
        "Papers with unknown year",
    ]
    assert "Section 1 count" in names
    total = result.checks[0]
    assert (total.expected, total.shown_in_view, total.shown_in_markdown) == (
        "4",
        "4",
        "4",
    )


def test_the_check_works_without_the_markdown_file(filled):
    store, md = filled
    result = count_check(store, 1)
    assert result.ok and all(c.shown_in_markdown is None for c in result.checks)


@pytest.mark.parametrize(
    ("old", "new", "name"),
    [
        ("- Total papers: 4", "- Total papers: 5", "Total papers"),
        ("- Redundant papers: 1", "- Redundant papers: 0", "Redundant papers"),
        (
            "- Publication years: 2021 to 2021",
            "- Publication years: 2020 to 2021",
            "Publication years",
        ),
        (
            "- Papers with unknown year: 0",
            "- Papers with unknown year: 1",
            "Papers with unknown year",
        ),
        ("  - Lab memory studies: 3", "  - Lab memory studies: 2", "Section 1 count"),
    ],
)
def test_a_wrong_number_in_the_markdown_is_reported(filled, old, new, name):
    store, md = filled
    edit(md, old, new)
    result = count_check(store, 1, md)
    assert not result.ok
    bad = [check for check in result.checks if not check.ok]
    assert [check.name for check in bad] == [name]


def test_a_wrong_number_in_the_view_is_reported(filled):
    store, md = filled
    real = store.tracker_view

    def wrong(tracker_id):
        view = real(tracker_id)
        view.coverage = view.coverage.model_copy(update={"total_count": 9})
        return view

    store.tracker_view = wrong
    result = count_check(store, 1, md)
    assert not result.ok
    assert result.checks[0].shown_in_view == "9" and result.checks[0].expected == "4"


def test_a_clean_run_has_no_quote_mismatches(filled):
    store, md = filled
    assert stored_quote_check(store, 1, md) == []


def first_quote_line(md):
    for line in md.read_text(encoding="utf-8").splitlines():
        if line.startswith('  - "'):
            return line
    raise AssertionError("no quote line")


def test_a_changed_page_is_reported(filled):
    store, md = filled
    edit(md, "[2] Paper Title 1, PDF p. 2:", "[2] Paper Title 1, PDF p. 3:")
    problems = stored_quote_check(store, 1, md)
    assert [p.kind for p in problems] == ["page_differs"]
    assert problems[0].paper_id == 1 and problems[0].quote_index == 0


def test_changed_text_is_reported(filled):
    store, md = filled
    edit(
        md,
        '[2] Paper Title 1, PDF p. 2: "Students',
        '[2] Paper Title 1, PDF p. 2: "Pupils',
    )
    kinds = [p.kind for p in stored_quote_check(store, 1, md)]
    assert "text_differs" in kinds


def test_a_verified_quote_shown_as_not_verified_is_reported(filled):
    store, md = filled
    text = md.read_text(encoding="utf-8")
    start = text.index("[2] ")
    line_end = text.index("\n", start)
    md.write_text(
        text[:line_end] + " Not verified: invented." + text[line_end:], encoding="utf-8"
    )
    kinds = [p.kind for p in stored_quote_check(store, 1, md)]
    assert kinds == ["flag_differs"]


def test_a_saved_flag_that_disagrees_with_the_recheck_is_reported(filled):
    store, md = filled
    store._papers[1].card.quotes[0].status = "not_found"
    kinds = [p.kind for p in stored_quote_check(store, 1, md)]
    assert "recheck_failed" in kinds and "flag_differs" in kinds


def test_a_quote_missing_from_the_markdown_is_reported(filled):
    store, md = filled
    line = first_quote_line(md)
    edit(md, line + "\n", "")
    problems = stored_quote_check(store, 1, md)
    assert [p.kind for p in problems] == ["missing_in_markdown"]


def test_a_missing_footnote_is_reported(filled):
    store, md = filled
    text = md.read_text(encoding="utf-8")
    lines = [row for row in text.splitlines() if not row.startswith("[2] ")]
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    problems = stored_quote_check(store, 1, md)
    assert "missing_in_markdown" in [p.kind for p in problems]


def test_duplicate_display_names_are_matched_in_order(tmp_path):
    store = new_store(tmp_path)
    fill_store(store, ("new_angle", "adds_to"))
    for paper in store._papers.values():
        paper.display_name = "Same Name"
    md = store.write_tracker_md(1)
    assert stored_quote_check(store, 1, md) == []
