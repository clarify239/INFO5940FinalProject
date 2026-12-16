import pytest
from research_tracker.storage.store import TrackerStore
from tests.u5_interface_persistence.support import (
    MemoryIndex,
    make_draft,
    store_settings,
)


@pytest.fixture
def index():
    return MemoryIndex()


@pytest.fixture
def store(tmp_path, index):
    opened = TrackerStore(store_settings(tmp_path / "data"), passage_index=index)
    yield opened
    opened.close()


def staged_rows(store):
    return store.db.execute("SELECT paper_id FROM staged_papers").fetchall()


def no_trace(store, index, paper_id, draft):
    tracker = store.get_tracker().tracker_id
    assert store.get_paper(paper_id) is None
    assert not store.paper_exists(tracker, draft.extracted.sha256)
    assert not store.files.pdf_path(draft.extracted.sha256).exists()
    assert paper_id not in index.papers
    assert staged_rows(store) == []
    count = store.db.execute(
        "SELECT count(*) FROM pages WHERE paper_id = ?", (paper_id,)
    ).fetchone()[0]
    assert count == 0


def test_a_commit_saves_everything(store, index):
    tracker = store.create_tracker("Question")
    draft = make_draft()
    paper = store.commit(tracker, draft)
    assert paper.paper_id == 1
    assert store.get_paper(1) == paper
    assert store.files.pdf_path(draft.extracted.sha256).is_file()
    assert index.papers[1]["name"] == "one"
    assert staged_rows(store) == []
    assert store.list_sections(tracker)[0].summary == ""


def test_the_callers_draft_is_not_changed(store):
    tracker = store.create_tracker("Question")
    draft = make_draft()
    store.commit(tracker, draft)
    assert draft.classification.citations[0].paper_id == "NEW"


def test_an_addition_rewrites_only_its_section_summary(store):
    tracker = store.create_tracker("Question")
    store.commit(tracker, make_draft(name="first"))
    draft = make_draft(name="second", kind="adds_to", section_id=1, target=1)
    draft.tracker_update.section_summary = "Updated summary."
    store.commit(tracker, draft)
    [section] = store.list_sections(tracker)
    assert section.name == "Synthetic angle first"
    assert section.summary == "Updated summary."


@pytest.mark.parametrize(
    "build",
    [
        lambda: make_draft(name="x", kind="adds_to", section_id=9, target=1),
        lambda: make_draft(name="x", kind="redundant", section_id=1, target=9),
    ],
)
def test_invalid_drafts_write_nothing(store, index, build):
    tracker = store.create_tracker("Question")
    store.commit(tracker, make_draft(name="first"))
    draft = build()
    with pytest.raises(ValueError):
        store.commit(tracker, draft)
    no_trace(store, index, 2, draft)


def test_limit_and_duplicate_are_checked_before_writing(tmp_path, index):
    store = TrackerStore(store_settings(tmp_path / "data"), passage_index=index)
    tracker = store.create_tracker("Question")
    store.commit(tracker, make_draft(name="first"))
    with pytest.raises(ValueError, match="duplicate"):
        store.commit(tracker, make_draft(name="first"))
    for number in range(2, 11):
        store.commit(tracker, make_draft(name=f"p{number}", kind="not_relevant"))
    with pytest.raises(ValueError, match="limit"):
        store.commit(tracker, make_draft(name="eleven", kind="not_relevant"))
    assert store.paper_count(tracker) == 10
    store.close()


def fail_in_pdf(store, index, monkeypatch):
    def broken(sha256, data):
        raise OSError("disk full")

    monkeypatch.setattr(store.files, "write_pdf", broken)


def fail_in_index(store, index, monkeypatch):
    index.fail_add_after_passages = True


def fail_in_transaction(store, index, monkeypatch):
    # the transaction context rolls back because the error is raised inside it.
    def inside(tracker_id, draft, record, sections, saved):
        with store.db.transaction() as connection:
            connection.execute(
                "UPDATE trackers SET overview = ? WHERE tracker_id = ?",
                ("half written", tracker_id),
            )
            raise RuntimeError("inside the final transaction")

    monkeypatch.setattr(store, "_save_rows", inside)


@pytest.mark.parametrize("breaker", [fail_in_pdf, fail_in_index, fail_in_transaction])
def test_a_failure_at_each_point_leaves_no_trace_and_frees_the_id(
    store, index, monkeypatch, breaker
):
    # q4: commit removes its own writes before re-raising.
    tracker = store.create_tracker("Question")
    store.commit(tracker, make_draft(name="first"))
    failed = make_draft(name="failed", kind="not_relevant")
    with monkeypatch.context() as patch:
        breaker(store, index, patch)
        with pytest.raises((OSError, RuntimeError)):
            store.commit(tracker, failed)
    index.fail_add_after_passages = False
    no_trace(store, index, 2, failed)
    assert store.get_tracker().overview == "Synthetic updated overview"
    assert store.commit(tracker, failed).paper_id == 2


def test_a_failed_undo_keeps_the_staged_row_and_the_id(store, index):
    # r1.2: the staged row is the only record of leftover index entries.
    tracker = store.create_tracker("Question")
    store.commit(tracker, make_draft(name="first"))
    index.fail_add_after_passages = True
    index.fail_delete = True
    failed = make_draft(name="failed", kind="not_relevant")
    with pytest.raises(RuntimeError):
        store.commit(tracker, failed)
    assert [row["paper_id"] for row in staged_rows(store)] == [2]
    assert 2 in index.papers
    index.fail_add_after_passages = False
    index.fail_delete = False
    third = store.commit(tracker, make_draft(name="third", kind="not_relevant"))
    assert third.paper_id == 3
    store.cleanup_uncommitted()
    assert staged_rows(store) == []
    assert 2 not in index.papers
    assert 3 in index.papers


def test_cleanup_removes_what_a_crash_left(store, index):
    tracker = store.create_tracker("Question")
    store.commit(tracker, make_draft(name="first"))
    crashed = make_draft(name="crashed", kind="not_relevant")
    sha = crashed.extracted.sha256
    store.db.execute(
        "INSERT INTO staged_papers VALUES (?, ?, ?, ?)", (2, tracker, sha, "now")
    )
    store.files.write_pdf(sha, b"%PDF-")
    index.add_paper(2, crashed.chunks, crashed.chunk_embeddings, [1.0, 0.0])
    (store.files.pdf_dir / "stray.pdf").write_bytes(b"%PDF-")
    leftover = store.files.data_dir / "tracker.md.abc.tmp"
    leftover.write_text("half")
    store.cleanup_uncommitted()
    assert staged_rows(store) == []
    assert 2 not in index.papers and 1 in index.papers
    assert sorted(p.name for p in store.files.pdf_dir.iterdir()) == [
        f"{make_draft(name='first').extracted.sha256}.pdf"
    ]
    assert not leftover.exists()
    assert store.commit(tracker, crashed).paper_id == 2


def test_cleanup_keeps_a_staged_row_it_cannot_clean(store, index):
    tracker = store.create_tracker("Question")
    store.db.execute(
        "INSERT INTO staged_papers VALUES (?, ?, ?, ?)", (1, tracker, "a" * 64, "now")
    )
    index.fail_delete = True
    store.cleanup_uncommitted()
    assert [row["paper_id"] for row in staged_rows(store)] == [1]
    index.fail_delete = False
    store.cleanup_uncommitted()
    assert staged_rows(store) == []


def test_cleanup_twice_equals_once(store, index):
    tracker = store.create_tracker("Question")
    store.commit(tracker, make_draft(name="first"))
    store.start_job(tracker, "b" * 64, "lost.pdf")
    first = store.cleanup_uncommitted()
    second = store.cleanup_uncommitted()
    assert first == second
    assert len(store.list_papers(tracker)) == 1


def test_cleanup_never_changes_committed_data(store):
    tracker = store.create_tracker("Question")
    paper = store.commit(tracker, make_draft(name="first"))
    view = store.tracker_view(tracker)
    store.cleanup_uncommitted()
    assert store.get_paper(paper.paper_id) == paper
    assert store.tracker_view(tracker).sections == view.sections
    assert store.pdf_path(paper.paper_id) is not None
