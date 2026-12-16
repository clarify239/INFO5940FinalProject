import json
import sys
from types import SimpleNamespace
import pytest
import research_tracker.evaluate as evaluate
from research_tracker.errors import ModelError
from research_tracker.evaluate import EvaluationError, main, run
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.pdf_intake import PdfRejected
from research_tracker.settings import load_settings
from tests.u4_summaries_integration.support import (
    FOUR_KINDS,
    QUESTION,
    RecordingStore,
    combined_script,
    extracted,
)

NAMES = ["paper1.pdf", "paper2.pdf", "paper3.pdf", "paper4.pdf"]


@pytest.fixture
def world(tmp_path, monkeypatch):
    papers = tmp_path / "papers"
    papers.mkdir()
    for name in NAMES:
        (papers / name).write_bytes(b"%PDF-stand-in")
    labels = tmp_path / "labels.json"
    labels.write_text(
        json.dumps(
            {
                "question": QUESTION,
                "papers": [
                    {"filename": "paper1.pdf", "kind": "new_angle"},
                    {
                        "filename": "paper2.pdf",
                        "kind": "adds_to",
                        "relationship": "agrees",
                    },
                    {
                        "filename": "paper3.pdf",
                        "kind": "redundant",
                        "with_filename": "paper1.pdf",
                    },
                    {"filename": "paper4.pdf", "kind": "not_relevant"},
                ],
            }
        ),
        encoding="utf-8",
    )
    folder = tmp_path / "eval-data"
    folder.mkdir()
    (folder / "old-result.txt").write_text("from an earlier run", encoding="utf-8")
    real = tmp_path / "data"
    real.mkdir()
    (real / "keep.txt").write_text("my real tracker", encoding="utf-8")
    monkeypatch.setattr(
        evaluate,
        "check_upload",
        lambda data, name, store, tracker_id, settings: extracted(name),
    )
    settings = load_settings({"data_dir": folder}, env_file=None)
    store = RecordingStore(folder)
    return tmp_path, papers, labels, settings, store


def go(world, script=None, **options):
    tmp_path, papers, labels, settings, store = world
    client = FakeModelClient(script or combined_script())
    return run(labels, papers, settings, client, store, **options)


def test_a_full_run_reports_every_part(world):
    report = go(world)
    assert [o.status for o in report.outcomes] == ["saved"] * 4
    assert report.labels.matched == 4 and report.labels.meets_target
    assert report.counts.ok and report.quotes == []
    assert report.checklist_entries == 4
    assert (world[3].data_dir / "quote-checklist.md").exists()
    steps = report.timing.per_step
    assert steps["extracting"].count == 4 and steps["indexing"].count == 4
    assert set(report.timing.per_paper) == set(NAMES)
    assert report.settings["thinking"] is False
    assert report.settings["model_name"] == "research-tracker-qwen3"


def test_the_eval_folder_is_cleared_and_the_real_folder_is_untouched(world):
    go(world)
    tmp_path = world[0]
    assert not (tmp_path / "eval-data" / "old-result.txt").exists()
    assert (tmp_path / "data" / "keep.txt").read_text(
        encoding="utf-8"
    ) == "my real tracker"


def test_a_new_run_archives_the_previous_report_checklist_and_timing(world):
    folder = world[3].data_dir
    old_checklist = "### old quote\n- [x] found\n"
    (folder / "report.md").write_text("thinking off report", encoding="utf-8")
    (folder / "quote-checklist.md").write_text(old_checklist, encoding="utf-8")
    (folder / "timing.jsonl").write_text("old timing line\n", encoding="utf-8")

    go(world)

    assert (folder / "report.previous.md").read_text(encoding="utf-8") == (
        "thinking off report"
    )
    assert (folder / "quote-checklist.previous.md").read_text(
        encoding="utf-8"
    ) == old_checklist
    assert (folder / "timing.previous.jsonl").read_text(
        encoding="utf-8"
    ) == "old timing line\n"
    assert "old timing line" not in (folder / "timing.jsonl").read_text(
        encoding="utf-8"
    )
    assert (folder / "quote-checklist.md").read_text(encoding="utf-8") != old_checklist


def test_archived_evaluation_artifacts_survive_another_run(world):
    folder = world[3].data_dir
    (folder / "report.md").write_text("first report", encoding="utf-8")
    evaluate.clear_eval_folder(world[3])
    (folder / "report.md").write_text("second report", encoding="utf-8")
    evaluate.clear_eval_folder(world[3])
    assert (folder / "report.previous.md").read_text(encoding="utf-8") == (
        "first report"
    )
    assert (folder / "report.previous-2.md").read_text(encoding="utf-8") == (
        "second report"
    )


def test_a_folder_not_named_eval_data_is_refused_and_left_alone(world):
    tmp_path, papers, labels, settings, store = world
    other = load_settings({"data_dir": tmp_path / "data"}, env_file=None)
    with pytest.raises(EvaluationError, match="eval-data"):
        run(labels, papers, other, FakeModelClient(combined_script()), store)
    assert (tmp_path / "data" / "keep.txt").exists()


def test_a_missing_paper_stops_before_anything_is_cleared(world):
    tmp_path, papers, labels, settings, store = world
    (papers / "paper3.pdf").unlink()
    with pytest.raises(EvaluationError) as caught:
        go(world)
    assert "paper3.pdf" in str(caught.value) and str(papers) in str(caught.value)
    assert (tmp_path / "eval-data" / "old-result.txt").exists()


def test_a_bad_label_file_stops_the_run(world):
    tmp_path, papers, labels, settings, store = world
    labels.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError):
        go(world)
    assert (tmp_path / "eval-data" / "old-result.txt").exists()


def test_a_failed_paper_is_reported_and_the_run_goes_on(world):
    report = go(world, combined_script(skip=(2,)))
    statuses = [o.status for o in report.outcomes]
    assert statuses == ["saved", "failed", "saved", "saved"]
    assert "could not be turned into a card" in report.outcomes[1].failure
    assert report.labels.matched == 3 and not report.labels.meets_target
    assert report.labels.rows[1].notes == ["The paper was not saved."]


def test_an_unexpected_paper_error_is_reported(world, monkeypatch):
    tmp_path, papers, labels, settings, store = world
    monkeypatch.setattr(
        evaluate,
        "check_upload",
        lambda data, name, current_store, tracker_id, current_settings: extracted(name),
    )

    class BrokenProcessor:
        def process(self, tracker_id, item):
            raise RuntimeError("unexpected failure detail")

    outcome = evaluate.process_paper(
        store,
        BrokenProcessor(),
        1,
        SimpleNamespace(filename=NAMES[0]),
        papers,
        settings,
    )
    assert outcome.status == "failed"
    assert outcome.failure == "Something went wrong while processing this paper."


def test_a_rejected_pdf_is_a_failed_paper(world, monkeypatch):
    def reject(data, name, store, tracker_id, settings):
        if name == "paper4.pdf":
            raise PdfRejected("This PDF has too little extractable text.")
        return extracted(name)

    monkeypatch.setattr(evaluate, "check_upload", reject)
    script = combined_script(FOUR_KINDS[:3])
    report = go(world, script)
    assert report.outcomes[3].failure == "This PDF has too little extractable text."
    assert [o.status for o in report.outcomes[:3]] == ["saved"] * 3


def test_the_thinking_setting_is_stated_in_the_report(world):
    tmp_path, papers, labels, settings, store = world
    on = load_settings({"data_dir": settings.data_dir, "thinking": True}, env_file=None)
    report = run(labels, papers, on, FakeModelClient(combined_script()), store)
    assert report.settings["thinking"] is True


def test_a_link_address_off_this_laptop_is_refused_before_clearing(world):
    with pytest.raises(EvaluationError, match="localhost"):
        go(world, base_url="http://example.com")
    assert (world[0] / "eval-data" / "old-result.txt").exists()


def test_without_a_real_store_the_run_says_so(world, monkeypatch):
    tmp_path, papers, labels, settings, store = world
    monkeypatch.setitem(sys.modules, "research_tracker.storage.store", None)
    with pytest.raises(EvaluationError, match="not built yet"):
        run(labels, papers, settings, FakeModelClient(combined_script()))


def test_the_command_line_builds_settings_and_writes_the_report(
    world, monkeypatch, capsys
):
    tmp_path, papers, labels, settings, store = world
    report = go(world)
    seen = {}

    def fake_run(labels_path, papers_dir, run_settings, client, base_url):
        seen.update(
            labels=labels_path,
            papers=papers_dir,
            settings=run_settings,
            base_url=base_url,
        )
        return report

    monkeypatch.setattr(evaluate, "run", fake_run)
    target = tmp_path / "out" / "off.md"
    code = main(
        ["run", "--labels", str(labels), "--thinking", "off", "--report", str(target)]
    )
    assert code == 0
    assert seen["settings"].thinking is False
    assert seen["settings"].data_dir.name == "eval-data"
    assert str(seen["papers"]) == "eval-papers"
    assert seen["base_url"] == "http://127.0.0.1:8000"
    assert target.read_text(encoding="utf-8") == capsys.readouterr().out
    main(["run", "--labels", str(labels), "--thinking", "on", "--report", str(target)])
    assert seen["settings"].thinking is True
    main(["run", "--labels", str(labels), "--report", str(target)])
    assert seen["settings"].thinking is False


def test_the_command_line_reports_problems_plainly(tmp_path, capsys):
    assert main(["run", "--labels", str(tmp_path / "none.json")]) == 2
    assert "does not exist" in capsys.readouterr().err
    assert main(["score-checklist", str(tmp_path / "none.md")]) == 2
    assert "does not exist" in capsys.readouterr().err


def test_the_default_label_file_is_the_team_file():
    assert (
        str(evaluate.DEFAULT_LABELS).replace("\\", "/")
        == "tests/fixtures/eval/labels.json"
    )
    assert str(evaluate.DEFAULT_PAPERS) == "eval-papers"


def test_scoring_a_checklist_from_the_command_line(world, capsys):
    go(world)
    path = world[3].data_dir / "quote-checklist.md"
    assert main(["score-checklist", str(path)]) == 0
    out = capsys.readouterr().out
    assert "Unmarked: 4" in out and "SC-2 is not met yet" in out


def test_model_errors_are_not_hidden(world):
    tmp_path, papers, labels, settings, store = world

    class Down(FakeModelClient):
        def embed(self, texts):
            raise ModelError("down")

    report = run(labels, papers, settings, Down(combined_script()), store)
    assert [o.status for o in report.outcomes] == ["failed"] * 4
    assert report.labels.matched == 0
