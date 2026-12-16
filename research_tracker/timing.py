import logging
import time
from contextlib import contextmanager
from pathlib import Path
from pydantic import ValidationError
from research_tracker.models import TimingRecord
from research_tracker.settings import Settings

TIMING_LOG_NAME = "timing.jsonl"
STEPS = ("extracting", "indexing", "writing_card", "comparing", "updating_tracker")

log = logging.getLogger(__name__)


def configuration_of(settings: Settings) -> dict[str, str | int | float | bool]:
    return {
        "thinking": settings.thinking,
        "context_length": settings.context_length,
        "comparison_cap": settings.comparison_cap,
        "seed_count": settings.seed_count,
        "chunk_bytes": settings.chunk_bytes,
        "embedding_model": settings.embedding_model,
    }


def format_record(record: TimingRecord) -> str:
    # the json text escapes line breaks, so one record is always one line.
    return record.model_dump_json()


def read_records(path: Path) -> tuple[list[TimingRecord], int]:
    records = []
    skipped = 0
    if not path.exists():
        return records, skipped
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            try:
                records.append(TimingRecord.model_validate_json(line))
            except ValidationError:
                skipped += 1
    return records, skipped


@contextmanager
def timed(store, step: str, settings: Settings, paper_label: str | None):
    start = time.perf_counter()
    try:
        yield
    finally:
        elapsed = time.perf_counter() - start
        record = TimingRecord(
            step=step,
            elapsed_seconds=elapsed,
            model_name=settings.model_name,
            configuration=configuration_of(settings),
            paper_label=paper_label,
        )
        try:
            store.append_timing(record)
        except Exception:
            # timing must never fail a paper.
            log.warning("could not write the timing record for %s", step, exc_info=True)
