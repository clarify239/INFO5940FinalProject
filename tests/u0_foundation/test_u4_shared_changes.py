import pytest
from pydantic import ValidationError
from research_tracker.errors import ProcessingFailed
from research_tracker.models import JobStatus, TimingRecord


def test_processing_failed_carries_step_and_message():
    error = ProcessingFailed("comparing", "The paper could not be compared.")
    assert error.step == "comparing"
    assert error.message == "The paper could not be compared."
    assert str(error) == "The paper could not be compared."
    assert isinstance(error, RuntimeError)


def test_processing_failed_needs_both_values():
    with pytest.raises(TypeError):
        ProcessingFailed("comparing")


def test_job_status_detail_is_optional():
    assert JobStatus().detail is None
    status = JobStatus(
        state="processing", step="writing_card", detail="card batch 2 of 4"
    )
    assert status.detail == "card batch 2 of 4"
    assert JobStatus.model_validate(status.model_dump()) == status


def test_timing_record_paper_label_is_optional():
    base = {
        "step": "indexing",
        "elapsed_seconds": 1.5,
        "model_name": "research-tracker-qwen3",
        "configuration": {"thinking": False},
    }
    assert TimingRecord(**base).paper_label is None
    record = TimingRecord(**base, paper_label="a.pdf")
    assert TimingRecord.model_validate_json(record.model_dump_json()) == record


def test_timing_record_rejects_blank_label():
    with pytest.raises(ValidationError):
        TimingRecord(
            step="indexing",
            elapsed_seconds=1,
            model_name="m",
            configuration={},
            paper_label="  ",
        )
