import threading
import pytest
from research_tracker.errors import Busy, ProcessingFailed
from research_tracker.jobs import BUSY_MESSAGE, GENERIC_FAILURE, ThreadedJobRunner
from tests.u4_summaries_integration.strategies import make_record
from tests.u4_summaries_integration.support import RecordingStore, extracted

WAIT = 10


class StubProcessor:
    """finishes only when the test says so, so no test depends on timing."""

    def __init__(self, store=None):
        self.store = store
        self.started = threading.Event()
        self.release = threading.Event()
        self.outcome = None
        self.jobs_seen_at_start = None
        self.calls = []

    def process(self, tracker_id, extracted, on_progress, on_detail, should_stop):
        self.calls.append(extracted.original_filename)
        if self.store is not None:
            self.jobs_seen_at_start = len(self.store.jobs)
        on_progress("writing_card")
        on_detail("card batch 1 of 2")
        self.started.set()
        assert self.release.wait(WAIT)
        self.started.clear()
        self.release.clear()
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return make_record(7, "new_angle", 1)


@pytest.fixture
def store(tmp_path):
    return RecordingStore(tmp_path)


@pytest.fixture
def parts(store):
    processor = StubProcessor(store)
    runner = ThreadedJobRunner(processor, store)
    runner.start()
    yield runner, processor, store
    processor.release.set()
    runner.stop(WAIT)


def finish(runner, processor):
    processor.release.set()
    runner._queue.join()


def test_idle_before_any_upload(parts):
    runner, processor, store = parts
    assert runner.status().state == "idle" and not runner.is_busy()


def test_a_paper_is_processed_and_reported_done(parts):
    runner, processor, store = parts
    runner.submit(1, extracted("a.pdf"))
    assert processor.started.wait(WAIT)
    status = runner.status()
    assert status.state == "processing" and status.original_filename == "a.pdf"
    assert status.step == "writing_card" and status.detail == "card batch 1 of 2"
    assert runner.is_busy()
    finish(runner, processor)
    status = runner.status()
    assert status.state == "done" and status.paper_id == 7
    assert not runner.is_busy() and store.finished == [1]


def test_the_job_record_is_saved_before_processing(parts):
    runner, processor, store = parts
    runner.submit(1, extracted("a.pdf"))
    assert processor.started.wait(WAIT)
    assert processor.jobs_seen_at_start == 1
    assert store.jobs[1][2] == "a.pdf"
    finish(runner, processor)


def test_a_second_upload_while_busy_is_refused(parts):
    runner, processor, store = parts
    runner.submit(1, extracted("a.pdf"))
    assert processor.started.wait(WAIT)
    with pytest.raises(Busy) as caught:
        runner.submit(1, extracted("b.pdf"))
    assert str(caught.value) == BUSY_MESSAGE
    assert runner.status().original_filename == "a.pdf"
    assert len(store.jobs) == 1
    finish(runner, processor)
    assert processor.calls == ["a.pdf"]


def test_two_simultaneous_uploads_let_only_one_in(store):
    processor = StubProcessor(store)
    runner = ThreadedJobRunner(processor, store)
    runner.start()
    barrier = threading.Barrier(2)
    results = []

    def attempt(name):
        barrier.wait(WAIT)
        try:
            runner.submit(1, extracted(name))
            results.append("accepted")
        except Busy:
            results.append("busy")

    threads = [threading.Thread(target=attempt, args=(n,)) for n in ("a.pdf", "b.pdf")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(WAIT)
    assert sorted(results) == ["accepted", "busy"]
    finish(runner, processor)
    runner.stop(WAIT)


def test_a_failed_start_job_releases_the_runner(store):
    processor = StubProcessor()
    runner = ThreadedJobRunner(processor, store)
    runner.start()
    real = store.start_job

    def broken(*args):
        raise OSError("disk full")

    store.start_job = broken
    with pytest.raises(OSError):
        runner.submit(1, extracted("a.pdf"))
    assert not runner.is_busy()
    store.start_job = real
    runner.submit(1, extracted("a.pdf"))
    finish(runner, processor)
    runner.stop(WAIT)
    assert processor.calls == ["a.pdf"]


def test_a_failed_paper_shows_its_message_and_allows_another_upload(parts):
    runner, processor, store = parts
    processor.outcome = ProcessingFailed("comparing", "It could not be compared.")
    runner.submit(1, extracted("a.pdf"))
    finish(runner, processor)
    status = runner.status()
    assert status.state == "failed" and status.error == "It could not be compared."
    assert status.paper_id is None and not runner.is_busy()
    assert store.finished == [1]
    processor.outcome = None
    runner.submit(1, extracted("b.pdf"))
    assert runner.status().error is None
    assert runner.status().state == "processing"
    finish(runner, processor)
    assert runner.status().state == "done"


def test_an_unexpected_error_becomes_the_generic_message_and_the_worker_lives(parts):
    runner, processor, store = parts
    processor.outcome = RuntimeError("secret internal detail")
    runner.submit(1, extracted("a.pdf"))
    finish(runner, processor)
    status = runner.status()
    assert status.error == GENERIC_FAILURE and "secret" not in status.error
    assert store.finished == [1] and not runner.is_busy()
    processor.outcome = None
    runner.submit(1, extracted("b.pdf"))
    finish(runner, processor)
    assert runner.status().state == "done"


def test_a_finish_job_error_does_not_leave_the_runner_busy(parts):
    runner, processor, store = parts

    def broken(job_id):
        raise OSError("cannot close")

    store.finish_job = broken
    runner.submit(1, extracted("a.pdf"))
    finish(runner, processor)
    assert not runner.is_busy() and runner.status().state == "done"


def test_status_is_a_copy(parts):
    runner, processor, store = parts
    copy = runner.status()
    copy.state = "failed"
    assert runner.status().state == "idle"


def test_stop_reaches_the_paper_in_flight_and_ends_the_worker(store):
    seen = []

    class Waiting:
        def process(self, tracker_id, extracted, on_progress, on_detail, should_stop):
            started.set()
            while not should_stop():
                stopped.wait(0.01)
            seen.append("stopped")
            raise ProcessingFailed("indexing", "Closing.")

    started = threading.Event()
    stopped = threading.Event()
    runner = ThreadedJobRunner(Waiting(), store)
    runner.start()
    runner.submit(1, extracted("a.pdf"))
    assert started.wait(WAIT)
    runner.stop(WAIT)
    assert seen == ["stopped"]
    assert runner._thread is not None and not runner._thread.is_alive()
    assert runner.status().state == "failed" and store.finished == [1]


def run_until_stopped(store, outcome):
    """a processor that waits for the stop flag, then ends with `outcome`."""

    class Waiting:
        def process(self, tracker_id, extracted, on_progress, on_detail, should_stop):
            started.set()
            while not should_stop():
                stopped.wait(0.01)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

    started = threading.Event()
    stopped = threading.Event()
    runner = ThreadedJobRunner(Waiting(), store)
    runner.start()
    runner.submit(1, extracted("a.pdf"))
    assert started.wait(WAIT)
    runner.stop(WAIT)
    return runner


def test_a_stopped_paper_leaves_its_job_open_for_the_notice(store):
    # u5 follow-up 1: the open job becomes the fr-11.6 notice at the next start.
    from research_tracker.processor import STOPPED

    runner = run_until_stopped(store, ProcessingFailed("indexing", STOPPED))
    assert store.finished == []
    assert runner.status().state == "failed" and not runner.is_busy()


def test_a_paper_saved_while_stopping_still_closes_its_job(store):
    # the stop flag alone must not leave a saved paper's job open.
    runner = run_until_stopped(store, make_record(7, "new_angle", 1))
    assert store.finished == [1]
    assert runner.status().state == "done"


def test_an_ordinary_failure_while_stopping_still_closes_its_job(store):
    runner = run_until_stopped(store, ProcessingFailed("comparing", "Other."))
    assert store.finished == [1]
    assert runner.status().error == "Other."


def test_a_stopped_runner_can_be_started_again(store):
    processor = StubProcessor(store)
    runner = ThreadedJobRunner(processor, store)
    runner.start()
    runner.stop(WAIT)
    runner.start()
    runner.submit(1, extracted("a.pdf"))
    finish(runner, processor)
    assert runner.status().state == "done"
    runner.stop(WAIT)
