import pytest
from research_tracker.errors import Busy
from research_tracker.jobs import ThreadedJobRunner
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.processor import MESSAGES, Processor
from tests.u4_summaries_integration.support import (
    FOUR_KINDS,
    combined_script,
    extracted,
    new_store,
    settings,
)

WAIT = 20


@pytest.fixture
def setup(tmp_path):
    store = new_store(tmp_path)
    holder = {}

    def build(script):
        client = FakeModelClient(script)
        runner = ThreadedJobRunner(Processor(store, client, settings()), store)
        runner.start()
        holder["runner"] = runner
        return runner

    yield store, build
    if "runner" in holder:
        holder["runner"].stop(WAIT)


def upload(runner, number):
    runner.submit(1, extracted(f"paper{number}.pdf"))
    runner._queue.join()
    return runner.status()


def test_four_papers_one_of_each_kind_through_the_job_runner(setup):
    store, build = setup
    runner = build(combined_script())
    overviews = []
    summaries = []
    for number, kind in enumerate(FOUR_KINDS, start=1):
        status = upload(runner, number)
        assert status.state == "done" and status.paper_id == number
        assert status.error is None
        paper = store.get_paper(number)
        assert paper.classification.kind == kind
        overviews.append(store.get_tracker().overview)
        summaries.append({s.section_id: s.summary for s in store.list_sections(1)})
    assert [p.classification.kind for p in store.list_papers(1)] == list(FOUR_KINDS)
    assert overviews[0] and overviews[1]
    assert overviews[2] == overviews[1] and overviews[3] == overviews[1]
    assert summaries[2] == summaries[1] and summaries[3] == summaries[1]
    assert store.list_papers(1)[3].primary_section_id is None
    assert len(store.list_sections(1)) == 1
    assert store.exports == 4 and store.commits == 4
    assert len(store.jobs) == 4 and store.finished == [1, 2, 3, 4]


def test_the_saved_files_match_the_collection(setup):
    store, build = setup
    runner = build(combined_script())
    for number in range(1, 5):
        upload(runner, number)
    text = (store.folder / "tracker.md").read_text(encoding="utf-8")
    assert "- Total papers: 4" in text and "- Redundant papers: 1" in text
    assert "  - Lab memory studies: 3" in text
    assert "Not relevant" in text
    steps = [record.step for record in store.timings]
    assert steps.count("indexing") == 4 and steps.count("comparing") == 4
    assert steps.count("updating_tracker") == 4
    log = (store.folder / "timing.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(log) == len(store.timings)
    assert {record.paper_label for record in store.timings} == {
        f"paper{n}.pdf" for n in range(1, 5)
    }


def test_a_failed_paper_changes_nothing_and_the_next_upload_works(setup):
    store, build = setup
    runner = build(combined_script(skip=(2,)))
    assert upload(runner, 1).state == "done"
    before = store.snapshot()
    status = upload(runner, 2)
    assert status.state == "failed"
    assert status.error == MESSAGES["writing_card"]
    assert status.error.endswith("Upload it again to retry.")
    assert store.snapshot() == before
    assert len(store.jobs) == 2 and store.finished == [1, 2]
    assert not runner.is_busy()
    assert upload(runner, 3).state == "done"
    assert [p.paper_id for p in store.list_papers(1)] == [1, 2]


def test_a_failed_commit_leaves_the_collection_as_it_was(setup):
    store, build = setup
    runner = build(combined_script())
    assert upload(runner, 1).state == "done"
    before = store.snapshot()
    real = store.commit

    def broken(tracker_id, draft):
        store.commits += 1
        raise RuntimeError("the database is locked")

    store.commit = broken
    status = upload(runner, 2)
    assert status.state == "failed" and status.error == MESSAGES["saving"]
    assert store.snapshot() == before
    store.commit = real


def test_a_failed_export_still_reports_done(setup):
    store, build = setup
    runner = build(combined_script())
    store.fail_export = True
    status = upload(runner, 1)
    assert status.state == "done" and status.error is None
    assert [p.paper_id for p in store.list_papers(1)] == [1]


def test_a_second_upload_while_one_runs_is_refused(setup):
    store, build = setup
    runner = build(combined_script())
    runner.submit(1, extracted("paper1.pdf"))
    with pytest.raises(Busy):
        runner.submit(1, extracted("paper2.pdf"))
    runner._queue.join()
    assert runner.status().state == "done"
    assert len(store.jobs) == 1
