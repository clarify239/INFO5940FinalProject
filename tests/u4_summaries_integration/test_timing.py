import json
import pytest
from hypothesis import given, settings as hyp_settings
from hypothesis import strategies as st
from research_tracker.models import TimingRecord
from research_tracker.settings import load_settings
from research_tracker.timing import (
    STEPS,
    TIMING_LOG_NAME,
    configuration_of,
    format_record,
    read_records,
    timed,
)


class ListStore:
    def __init__(self, fail=False):
        self.records = []
        self.fail = fail

    def append_timing(self, record):
        if self.fail:
            raise OSError("disk full")
        self.records.append(record)


@pytest.fixture
def settings():
    return load_settings(env_file=None)


def test_constants():
    assert TIMING_LOG_NAME == "timing.jsonl"
    assert STEPS == (
        "extracting",
        "indexing",
        "writing_card",
        "comparing",
        "updating_tracker",
    )


def test_one_record_per_step_with_settings(settings):
    store = ListStore()
    with timed(store, "indexing", settings, "a.pdf"):
        pass
    assert len(store.records) == 1
    record = store.records[0]
    assert record.step == "indexing" and record.paper_label == "a.pdf"
    assert record.model_name == settings.model_name
    assert record.elapsed_seconds >= 0
    assert record.configuration == configuration_of(settings)
    assert record.configuration["thinking"] is False


def test_a_failing_step_is_still_timed(settings):
    store = ListStore()
    with pytest.raises(ValueError):
        with timed(store, "comparing", settings, "a.pdf"):
            raise ValueError("boom")
    assert [record.step for record in store.records] == ["comparing"]


def test_append_failure_is_ignored(settings):
    store = ListStore(fail=True)
    with timed(store, "indexing", settings, None):
        pass
    assert store.records == []


def test_bad_lines_are_skipped_and_counted(tmp_path, settings):
    path = tmp_path / TIMING_LOG_NAME
    store = ListStore()
    with timed(store, "indexing", settings, "a.pdf"):
        pass
    good = format_record(store.records[0])
    path.write_text(f"{good}\nnot json\n\n{{}}\n{good}\n", encoding="utf-8")
    records, skipped = read_records(path)
    assert len(records) == 2 and skipped == 2


def test_missing_log_reads_as_empty(tmp_path):
    assert read_records(tmp_path / "none.jsonl") == ([], 0)


def test_the_line_holds_only_the_record_fields(settings):
    store = ListStore()
    with timed(store, "indexing", settings, "a.pdf"):
        pass
    data = json.loads(format_record(store.records[0]))
    assert set(data) == {
        "step",
        "elapsed_seconds",
        "model_name",
        "configuration",
        "paper_label",
    }


records = st.builds(
    TimingRecord,
    step=st.sampled_from(STEPS),
    elapsed_seconds=st.floats(0, 10000, allow_nan=False, allow_infinity=False),
    model_name=st.text(min_size=1, max_size=20).filter(lambda s: bool(s.strip())),
    configuration=st.dictionaries(
        st.text(min_size=1, max_size=8),
        st.one_of(st.integers(), st.booleans(), st.text(max_size=8)),
        max_size=4,
    ),
    paper_label=st.one_of(
        st.none(), st.text(min_size=1, max_size=20).filter(lambda s: bool(s.strip()))
    ),
)


@hyp_settings(max_examples=100)
@given(st.lists(records, max_size=6))
def test_round_trip_through_the_log(tmp_path_factory, items):
    path = tmp_path_factory.mktemp("log") / TIMING_LOG_NAME
    with path.open("w", encoding="utf-8") as handle:
        for item in items:
            line = format_record(item)
            assert "\n" not in line
            handle.write(line + "\n")
    read, skipped = read_records(path)
    assert read == items and skipped == 0
