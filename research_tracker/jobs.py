"""the job runner. one worker thread runs one paper at a time."""

import logging
import queue
import threading
from typing import Protocol
from research_tracker.errors import Busy, ProcessingFailed
from research_tracker.models import ExtractedPdf, JobStatus
from research_tracker.processor import STOPPED

log = logging.getLogger(__name__)

BUSY_MESSAGE = "Wait until the current paper finishes."
GENERIC_FAILURE = (
    "Something went wrong while processing this paper. Upload it again to retry."
)


class JobRunner(Protocol):
    def start(self) -> None: ...
    def stop(self, timeout: float) -> None: ...
    def submit(self, tracker_id: int, extracted: ExtractedPdf) -> None: ...
    def status(self) -> JobStatus: ...
    def is_busy(self) -> bool: ...


class ThreadedJobRunner:
    def __init__(self, processor, store) -> None:
        self.processor = processor
        self.store = store
        self._lock = threading.Lock()
        self._busy = False
        self._status = JobStatus()
        self._queue: queue.Queue = queue.Queue()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._work, daemon=True)
        self._thread.start()

    def stop(self, timeout: float) -> None:
        self._stop.set()
        self._queue.put(None)
        if self._thread is not None:
            self._thread.join(timeout)

    def submit(self, tracker_id: int, extracted: ExtractedPdf) -> None:
        with self._lock:
            if self._busy:
                raise Busy(BUSY_MESSAGE)
            self._busy = True
        try:
            job_id = self.store.start_job(
                tracker_id, extracted.sha256, extracted.original_filename
            )
        except BaseException:
            with self._lock:
                self._busy = False
            raise
        with self._lock:
            self._status = JobStatus(
                state="processing", original_filename=extracted.original_filename
            )
        self._queue.put((job_id, tracker_id, extracted))

    def status(self) -> JobStatus:
        with self._lock:
            return self._status.model_copy()

    def is_busy(self) -> bool:
        with self._lock:
            return self._busy

    def _set(self, **changes) -> None:
        with self._lock:
            self._status = self._status.model_copy(update=changes)

    def _work(self) -> None:
        while not self._stop.is_set():
            item = self._queue.get()
            try:
                if item is not None and not self._stop.is_set():
                    self._run(*item)
            finally:
                self._queue.task_done()

    def _run(self, job_id: int, tracker_id: int, extracted: ExtractedPdf) -> None:
        name = extracted.original_filename
        stopped = False
        try:
            record = self.processor.process(
                tracker_id,
                extracted,
                on_progress=lambda step: self._set(step=step, detail=None),
                on_detail=lambda text: self._set(detail=text or None),
                should_stop=self._stop.is_set,
            )
            final = JobStatus(state="done", original_filename=name)
            final.paper_id = record.paper_id
        except ProcessingFailed as error:
            final = JobStatus(state="failed", original_filename=name)
            final.error = error.message
            stopped = error.message == STOPPED
        except Exception:
            log.exception("a paper failed in an unexpected way")
            final = JobStatus(state="failed", original_filename=name)
            final.error = GENERIC_FAILURE
        if stopped:
            # the app is closing before the save. the open job becomes the notice at
            # the next start (fr-11.6), as for a paper still queued at stop().
            log.info("leaving the job of a stopped paper open for the next start")
        else:
            try:
                self.store.finish_job(job_id)
            except Exception:
                log.warning("the job record could not be closed", exc_info=True)
        with self._lock:
            self._status = final
            self._busy = False
