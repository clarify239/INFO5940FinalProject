import json
import logging
import pytest
from research_tracker.export import render_markdown
from research_tracker.models import TimingRecord
from research_tracker.storage.store import TrackerStore
from tests.u5_interface_persistence.support import (
    MemoryIndex,
    make_draft,
    store_settings,
)


@pytest.fixture
def store(tmp_path):
    opened = TrackerStore(
        store_settings(tmp_path / "data"), passage_index=MemoryIndex()
    )
    yield opened
    opened.close()


def test_store_opens_its_data_folder(tmp_path):
    store = TrackerStore(store_settings(tmp_path / "data"), passage_index=MemoryIndex())
    assert (tmp_path / "data" / "tracker.sqlite3").is_file()
    assert (tmp_path / "data" / "pdfs").is_dir()
    store.close()


def test_default_index_is_chroma_in_the_data_folder(tmp_path):
    store = TrackerStore(store_settings(tmp_path / "data"))
    tracker = store.create_tracker("Question")
    paper = store.commit(tracker, make_draft())
    passage = store.get_passage(paper.paper_id, "p1-c1")
    assert passage is not None and passage.display_name == "one"
    assert (tmp_path / "data" / "chroma").is_dir()
    store.close()


def test_one_tracker_only(store):
    assert store.get_tracker() is None
    tracker = store.create_tracker("How does sleep affect mood?")
    assert store.get_tracker().question == "How does sleep affect mood?"
    assert store.get_tracker_by_id(tracker).overview == ""
    assert store.get_tracker_by_id(99) is None
    with pytest.raises(ValueError):
        store.create_tracker("Another")


def test_reads_on_an_unknown_tracker_raise(store):
    for read in (store.paper_count, store.list_papers, store.list_sections):
        with pytest.raises(ValueError):
            read(5)


def test_reads_return_committed_papers_in_order(store):
    tracker = store.create_tracker("Question")
    first = store.commit(tracker, make_draft(name="first"))
    second = store.commit(
        tracker, make_draft(name="second", kind="adds_to", section_id=1, target=1)
    )
    off = store.commit(tracker, make_draft(name="off", kind="not_relevant"))
    assert [p.paper_id for p in store.list_papers(tracker)] == [1, 2, 3]
    assert store.relevant_paper_ids(tracker) == {first.paper_id, second.paper_id}
    assert store.get_paper(off.paper_id).primary_section_id is None
    assert store.get_paper(42) is None
    assert store.get_pages(first.paper_id) == make_draft().extracted.pages
    with pytest.raises(ValueError):
        store.get_pages(42)


def test_search_and_similar_cards_skip_not_relevant_papers(store):
    tracker = store.create_tracker("Question")
    store.commit(tracker, make_draft(name="first"))
    store.commit(tracker, make_draft(name="off", kind="not_relevant"))
    everyone = {1, 2}
    assert [p.paper_id for p in store.similar_cards([1.0, 0.0], everyone, 3)] == [1]
    assert {p.paper_id for p in store.search_passages([1.0, 0.0], everyone, 3)} == {1}
    assert store.similar_cards([1.0, 0.0], {2}, 3) == []
    assert store.search_passages([1.0, 0.0], everyone, 0) == []


def test_get_passage_only_for_committed_papers(store):
    tracker = store.create_tracker("Question")
    store.commit(tracker, make_draft())
    store.index.papers[7] = store.index.papers[1]
    assert store.get_passage(1, "p1-c1").text == make_draft().extracted.pages[0]
    assert store.get_passage(7, "p1-c1") is None
    assert store.get_passage(1, "p9-c9") is None


def test_tracker_view_holds_sections_papers_and_notices(store):
    tracker = store.create_tracker("Question")
    store.commit(tracker, make_draft(name="first"))
    store.commit(tracker, make_draft(name="off", kind="not_relevant"))
    job = store.start_job(tracker, "c" * 64, "lost.pdf")
    store.cleanup_uncommitted()
    view = store.tracker_view(tracker)
    assert [s.name for s in view.sections] == ["Synthetic angle first"]
    assert [p.paper_id for p in view.papers] == [1]
    assert [p.paper_id for p in view.not_relevant] == [2]
    assert view.coverage.total_count == 2
    assert [n.notice_id for n in view.notices] == [job]
    assert view.tracker.overview == "Synthetic updated overview"


def test_jobs_and_notices(store):
    tracker = store.create_tracker("Question")
    done = store.start_job(tracker, "a" * 64, "done.pdf")
    lost = store.start_job(tracker, "b" * 64, "lost.pdf")
    assert lost > done
    store.finish_job(done)
    assert store.list_notices(tracker) == []
    notices = store.cleanup_uncommitted()
    assert [(n.notice_id, n.original_filename) for n in notices] == [(lost, "lost.pdf")]
    assert store.list_notices(tracker) == notices
    store.dismiss_notice(lost)
    store.dismiss_notice(lost)
    store.dismiss_notice(999)
    assert store.list_notices(tracker) == []
    assert store.db.execute("SELECT count(*) FROM jobs").fetchone()[0] == 0


def test_dismiss_does_not_remove_an_open_job(store):
    tracker = store.create_tracker("Question")
    job = store.start_job(tracker, "a" * 64, "busy.pdf")
    store.dismiss_notice(job)
    assert store.db.execute("SELECT state FROM jobs").fetchone()[0] == "open"


def test_start_job_needs_a_tracker(store):
    with pytest.raises(ValueError):
        store.start_job(1, "a" * 64, "x.pdf")


def test_pdf_path_by_committed_id_only(store, caplog):
    tracker = store.create_tracker("Question")
    paper = store.commit(tracker, make_draft())
    path = store.pdf_path(paper.paper_id)
    assert path.read_bytes() == b"%PDF-synthetic-one"
    assert store.pdf_path(99) is None
    path.unlink()
    with caplog.at_level(logging.WARNING):
        assert store.pdf_path(paper.paper_id) is None
    assert "missing" in caplog.text


def test_write_tracker_md_matches_the_rendered_view(store):
    tracker = store.create_tracker("Question")
    store.commit(tracker, make_draft())
    path = store.write_tracker_md(tracker)
    view = store.tracker_view(tracker)
    passages = {(1, "p1-c1"): store.get_passage(1, "p1-c1")}
    assert path.read_text(encoding="utf-8") == render_markdown(view, passages)
    assert path.name == "tracker.md"


def test_timing_uses_one_json_line_per_record(store):
    record = TimingRecord(
        step="indexing", elapsed_seconds=1.5, model_name="m", configuration={"a": 1}
    )
    store.append_timing(record)
    store.append_timing(record)
    lines = store.files.timing_log.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2 and json.loads(lines[0])["step"] == "indexing"


def test_data_survives_reopening(tmp_path):
    settings = store_settings(tmp_path / "data")
    index = MemoryIndex()
    store = TrackerStore(settings, passage_index=index)
    tracker = store.create_tracker("Question")
    paper = store.commit(tracker, make_draft())
    store.close()
    again = TrackerStore(settings, passage_index=index)
    assert again.get_paper(paper.paper_id) == paper
    assert again.list_sections(tracker)[0].name == "Synthetic angle one"
    again.close()
