"""live test: one small paper through the processor with the real model.

it needs Ollama running with both models installed. it is skipped by default
and runs in Build and Test with `uv run pytest -m model`.
"""

import pytest
from research_tracker.model_client.ollama import OllamaClient
from research_tracker.pdf_intake import check_upload
from research_tracker.processor import Processor
from research_tracker.settings import load_settings
from research_tracker.tracker_updater import OVERVIEW_MAX_CHARS, SUMMARY_MAX_CHARS
from tests.u1_pdf_retrieval.conftest import pdf_factory
from tests.u4_summaries_integration.support import QUESTION, RecordingStore

pytestmark = pytest.mark.model

PAGES = [
    "Weekly note review and exam scores. We surveyed two hundred students "
    "across four courses during one semester and asked how they took notes "
    "during lectures and how they reviewed those notes before an exam.",
    "Students who reviewed their notes weekly scored higher on the final exam "
    "than students who reviewed them only once, and the difference was larger "
    "in courses with a cumulative final. We did not test students who took "
    "notes on a laptop, and all students came from one university.",
]
STEPS = {"indexing", "writing_card", "comparing", "updating_tracker"}


def test_live_paper_through_the_processor(pdf_factory, tmp_path):
    settings = load_settings({"data_dir": tmp_path}, env_file=None)
    store = RecordingStore(tmp_path)
    store.create_tracker(QUESTION)
    data = pdf_factory(PAGES)
    extracted = check_upload(data, "live-paper.pdf", store, 1, settings)
    client = OllamaClient(settings)
    progress = []
    try:
        record = Processor(store, client, settings).process(
            1, extracted, on_progress=progress.append
        )
    finally:
        client.close()
    assert STEPS <= set(progress)
    assert record.classification.kind == "new_angle"
    tracker = store.get_tracker()
    summary = store.list_sections(1)[0].summary
    assert 0 < len(summary) <= SUMMARY_MAX_CHARS
    assert 0 < len(tracker.overview) <= OVERVIEW_MAX_CHARS
    recorded = {item.step for item in store.timings}
    assert STEPS <= recorded
    assert all(item.elapsed_seconds > 0 for item in store.timings)
    assert (tmp_path / "timing.jsonl").exists()
    assert (tmp_path / "tracker.md").exists()
