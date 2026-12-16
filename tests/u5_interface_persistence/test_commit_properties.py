import tempfile
from pathlib import Path
from hypothesis import given, settings, strategies as st
from research_tracker.storage.store import TrackerStore
from tests.u5_interface_persistence.support import (
    MemoryIndex,
    make_draft,
    store_settings,
)

SETTINGS = settings(max_examples=40, derandomize=False, deadline=None)
FAILURES = ["none", "pdf", "index", "transaction"]


def break_store(store, index, failure):
    """make the next commit fail at one point. returns a function that undoes it."""
    if failure == "pdf":
        real = store.files.write_pdf

        def broken(sha256, data):
            raise OSError("disk full")

        store.files.write_pdf = broken
        return lambda: setattr(store.files, "write_pdf", real)
    if failure == "index":
        index.fail_add_after_passages = True
        return lambda: setattr(index, "fail_add_after_passages", False)
    if failure == "transaction":

        def inside(tracker_id, draft, record, sections, saved):
            with store.db.transaction() as connection:
                connection.execute("DELETE FROM sections")
                raise RuntimeError("inside the final transaction")

        store._save_rows = inside
        return lambda: delattr(store, "_save_rows")
    return lambda: None


@SETTINGS
@given(st.lists(st.sampled_from(FAILURES), min_size=1, max_size=10))
def test_commit_sequence_keeps_exactly_the_successful_papers(plan):
    # pbt-03. undo always succeeds here, so ids stay 1..n with no gaps.
    with tempfile.TemporaryDirectory() as folder:
        index = MemoryIndex()
        store = TrackerStore(store_settings(Path(folder) / "data"), passage_index=index)
        tracker = store.create_tracker("Question")
        saved = []
        failed = []
        for number, failure in enumerate(plan):
            draft = make_draft(name=f"paper{number}", kind="not_relevant")
            restore = break_store(store, index, failure)
            try:
                paper = store.commit(tracker, draft)
            except (OSError, RuntimeError):
                failed.append(draft)
            else:
                assert failure == "none"
                saved.append(draft.extracted.sha256)
                assert paper.paper_id == len(saved)
            finally:
                restore()
        papers = store.list_papers(tracker)
        assert [p.paper_id for p in papers] == list(range(1, len(saved) + 1))
        assert set(index.papers) == {p.paper_id for p in papers}
        on_disk = {path.stem for path in store.files.pdf_dir.iterdir()}
        assert on_disk == set(saved)
        for draft in failed:
            assert not store.paper_exists(tracker, draft.extracted.sha256)
        staged = store.db.execute("SELECT count(*) FROM staged_papers").fetchone()[0]
        assert staged == 0
        store.close()
