import pytest
from research_tracker.models import PassageRef


def test_commit_resolves_new(store_factory, draft_factory):
    store = store_factory()
    tracker = store.create_tracker("Question")
    draft = draft_factory()
    assert store.paper_count(tracker) == 0 and not store.paper_exists(
        tracker, draft.extracted.sha256
    )
    paper = store.commit(tracker, draft)
    assert store.paper_count(tracker) == 1 and store.paper_exists(
        tracker, draft.extracted.sha256
    )
    assert paper.card.findings[0].passages[0].paper_id == paper.paper_id
    assert paper.classification.citations[0].paper_id == paper.paper_id
    assert store.get_tracker().overview == draft.tracker_update.overview
    paper.card.title = "changed externally"
    assert store.get_paper(paper.paper_id).card.title == "one"


def test_search_filters_unrelated(store_factory, draft_factory):
    store = store_factory()
    tracker = store.create_tracker("Question")
    relevant = store.commit(tracker, draft_factory())
    irrelevant = store.commit(tracker, draft_factory("off-topic", kind="not_relevant"))
    assert store.paper_count(tracker) == 2
    assert store.relevant_paper_ids(tracker) == {relevant.paper_id}
    assert store.get_paper(irrelevant.paper_id) is not None
    allowed = {relevant.paper_id, irrelevant.paper_id, 999}
    assert [p.paper_id for p in store.similar_cards([1, 0], allowed, 5)] == [
        relevant.paper_id
    ]
    assert {p.paper_id for p in store.search_passages([1, 0], allowed, 5)} == {
        relevant.paper_id
    }


def test_chunks_are_paper_scoped(store_factory, draft_factory):
    store = store_factory()
    tracker = store.create_tracker("Question")
    a = store.commit(tracker, draft_factory("a"))
    b = store.commit(tracker, draft_factory("b"))
    first = store.get_passage(a.paper_id, "p1-c1")
    second = store.get_passage(b.paper_id, "p1-c1")
    assert first.chunk_id == second.chunk_id and first.paper_id != second.paper_id
    assert first.display_name == "a" and second.display_name == "b"


def test_prior_cards_unchanged_by_addition(store_factory, draft_factory):
    store = store_factory()
    tracker = store.create_tracker("Question")
    first = store.commit(tracker, draft_factory())
    before = store.get_paper(first.paper_id).model_dump()
    added = store.commit(
        tracker,
        draft_factory(
            "adds",
            kind="adds_to",
            section_id=first.primary_section_id,
            target=first.paper_id,
        ),
    )
    assert added.primary_section_id == first.primary_section_id
    assert store.get_paper(first.paper_id).model_dump() == before


def test_bad_source_does_not_publish(store_factory, draft_factory):
    store = store_factory()
    tracker = store.create_tracker("Question")
    draft = draft_factory()
    draft.card.findings[0].passages = [
        PassageRef(paper_id="NEW", chunk_id="unknown", pdf_page=1)
    ]
    with pytest.raises(ValueError):
        store.commit(tracker, draft)
    assert store.list_papers(tracker) == [] and store.list_sections(tracker) == []


def test_duplicate_commit_rejected(store_factory, draft_factory):
    store = store_factory()
    tracker = store.create_tracker("Question")
    draft = draft_factory()
    store.commit(tracker, draft)
    with pytest.raises(ValueError):
        store.commit(tracker, draft)
    assert store.paper_count(tracker) == 1


def test_failed_save_keeps_snapshot(store_factory, draft_factory, break_next_commit):
    store = store_factory()
    tracker = store.create_tracker("Question")
    store.commit(tracker, draft_factory("old"))
    before = store.list_papers(tracker)
    break_next_commit(store)
    failed = draft_factory("failed")
    with pytest.raises(RuntimeError):
        store.commit(tracker, failed)
    assert store.list_papers(tracker) == before
    assert not store.paper_exists(tracker, failed.extracted.sha256)
    assert store.commit(tracker, failed).paper_id == 2


def test_all_saved_papers_use_limit(store_factory, draft_factory):
    store = store_factory()
    tracker = store.create_tracker("Question")
    for number in range(10):
        store.commit(tracker, draft_factory(str(number), kind="not_relevant"))
    assert store.paper_count(tracker) == 10
    assert store.list_sections(tracker) == []
    with pytest.raises(ValueError):
        store.commit(tracker, draft_factory("eleventh"))
    assert store.paper_count(tracker) == 10


def test_redundant_paper_keeps_section(store_factory, draft_factory):
    store = store_factory()
    tracker = store.create_tracker("Question")
    first = store.commit(tracker, draft_factory())
    draft = draft_factory(
        "repeat",
        kind="redundant",
        section_id=first.primary_section_id,
        target=first.paper_id,
    )
    saved = store.commit(tracker, draft)
    assert saved.primary_section_id == first.primary_section_id
    assert store.paper_count(tracker) == 2
    assert len(store.list_sections(tracker)) == 1


@pytest.mark.parametrize("source", ["missing", "not_relevant", "wrong_page"])
def test_bad_saved_citation(store_factory, draft_factory, source):
    store = store_factory()
    tracker = store.create_tracker("Question")
    kind = "not_relevant" if source == "not_relevant" else "new_angle"
    first = store.commit(tracker, draft_factory("first", kind=kind))
    paper_id = 999 if source == "missing" else first.paper_id
    page = 2 if source == "wrong_page" else 1
    draft = draft_factory("second")
    draft.tracker_update.citations = [
        PassageRef(paper_id=paper_id, chunk_id="p1-c1", pdf_page=page)
    ]
    before = store.list_sections(tracker)
    with pytest.raises(ValueError):
        store.commit(tracker, draft)
    assert store.paper_count(tracker) == 1
    assert store.list_sections(tracker) == before


@pytest.mark.parametrize(
    "defect", ["dimension", "duplicate_chunk", "source_text", "source_page"]
)
def test_bad_chunks_leave_no_paper(store_factory, draft_factory, defect):
    store = store_factory()
    tracker = store.create_tracker("Question")
    draft = draft_factory()
    if defect == "dimension":
        draft.card_embedding = [1.0]
    elif defect == "duplicate_chunk":
        draft.chunks.append(draft.chunks[0].model_copy())
        draft.chunk_embeddings.append([1.0, 0.0])
    elif defect == "source_text":
        draft.extracted.pages[0] = "Different source text"
    else:
        draft.chunks[0].pdf_page = 20
    with pytest.raises((ValueError, RuntimeError)):
        store.commit(tracker, draft)
    assert store.paper_count(tracker) == 0
    assert not store.list_sections(tracker)


# u5 additions: jobs, notices, cleanup, tracker view and the commit-failure rule.


def test_failed_commit_leaves_no_trace(store_factory, draft_factory, break_next_commit):
    # u4 commit-failure design: commit removes its own partial writes.
    store = store_factory()
    tracker = store.create_tracker("Question")
    failed = draft_factory("failed")
    break_next_commit(store)
    with pytest.raises(RuntimeError):
        store.commit(tracker, failed)
    assert store.list_papers(tracker) == [] and store.list_sections(tracker) == []
    assert store.get_passage(1, "p1-c1") is None
    assert store.get_tracker().overview == ""
    assert store.cleanup_uncommitted() == []


def test_jobs_become_notices_only_when_left_open(store_factory):
    store = store_factory()
    tracker = store.create_tracker("Question")
    finished = store.start_job(tracker, "a" * 64, "done.pdf")
    lost = store.start_job(tracker, "b" * 64, "lost.pdf")
    store.finish_job(finished)
    assert store.list_notices(tracker) == []
    notices = store.cleanup_uncommitted()
    assert [(n.notice_id, n.original_filename) for n in notices] == [(lost, "lost.pdf")]
    assert store.list_notices(tracker) == notices
    assert store.tracker_view(tracker).notices == notices
    store.dismiss_notice(lost)
    store.dismiss_notice(lost)
    assert store.list_notices(tracker) == []
    assert store.cleanup_uncommitted() == []


def test_cleanup_keeps_committed_papers(store_factory, draft_factory):
    store = store_factory()
    tracker = store.create_tracker("Question")
    paper = store.commit(tracker, draft_factory())
    store.cleanup_uncommitted()
    assert store.get_paper(paper.paper_id) == paper
    assert store.get_passage(paper.paper_id, "p1-c1") is not None


def test_tracker_view_splits_relevant_and_not_relevant(store_factory, draft_factory):
    store = store_factory()
    tracker = store.create_tracker("Question")
    first = store.commit(tracker, draft_factory("first"))
    off = store.commit(tracker, draft_factory("off", kind="not_relevant"))
    view = store.tracker_view(tracker)
    assert view.tracker.question == "Question"
    assert [p.paper_id for p in view.papers] == [first.paper_id]
    assert [p.paper_id for p in view.not_relevant] == [off.paper_id]
    assert [s.section_id for s in view.sections] == [first.primary_section_id]
    assert view.coverage.total_count == 2
    assert view.coverage.section_counts == {first.primary_section_id: 1}


def test_pdf_path_and_tracker_md_are_real_store_only(
    store_factory, draft_factory, store_kind
):
    if store_kind == "fake":
        pytest.skip("the in-memory fake writes no files")
    store = store_factory()
    tracker = store.create_tracker("Question")
    draft = draft_factory()
    paper = store.commit(tracker, draft)
    assert store.pdf_path(paper.paper_id).read_bytes() == draft.extracted.data
    assert store.pdf_path(999) is None
    text = store.write_tracker_md(tracker).read_text(encoding="utf-8")
    assert text.startswith("# Question")


def test_failed_commit_removes_its_pdf(
    store_factory, draft_factory, break_next_commit, store_kind
):
    if store_kind == "fake":
        pytest.skip("the in-memory fake writes no files")
    store = store_factory()
    tracker = store.create_tracker("Question")
    failed = draft_factory("failed")
    break_next_commit(store)
    with pytest.raises(RuntimeError):
        store.commit(tracker, failed)
    assert not store.files.pdf_path(failed.extracted.sha256).exists()
    staged = store.db.execute("SELECT count(*) FROM staged_papers").fetchone()[0]
    assert staged == 0
