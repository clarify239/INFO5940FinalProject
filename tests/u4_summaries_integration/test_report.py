from research_tracker.evaluate.checks import CountCheck, CountResult, QuoteMismatch
from research_tracker.evaluate.labels import LabelResult, LabelRow
from research_tracker.evaluate.report import (
    EvalReport,
    PaperOutcome,
    TimingSummary,
    render_checklist_result,
    render_report,
    timing_summary,
)
from research_tracker.evaluate.checklist import ChecklistResult
from research_tracker.models import TimingRecord
from research_tracker.timing import format_record


def record(step, seconds, label):
    return TimingRecord(
        step=step,
        elapsed_seconds=seconds,
        model_name="m",
        configuration={"thinking": False},
        paper_label=label,
    )


def test_timing_summary_groups_by_step_and_by_paper(tmp_path):
    log = tmp_path / "timing.jsonl"
    items = [
        record("indexing", 2.0, "a.pdf"),
        record("indexing", 4.0, "b.pdf"),
        record("comparing", 10.0, "a.pdf"),
        record("extracting", 1.0, None),
    ]
    log.write_text(
        "\n".join(format_record(item) for item in items) + "\nbroken line\n",
        encoding="utf-8",
    )
    summary = timing_summary(log)
    assert summary.per_step["indexing"].count == 2
    assert summary.per_step["indexing"].average == 3.0
    assert summary.per_step["indexing"].longest == 4.0
    assert summary.per_paper == {"a.pdf": 12.0, "b.pdf": 4.0, "(no paper)": 1.0}
    assert summary.skipped_lines == 1


def test_a_missing_log_gives_an_empty_summary(tmp_path):
    summary = timing_summary(tmp_path / "none.jsonl")
    assert summary.per_step == {} and summary.per_paper == {}


def make_report(meets=True, counts_ok=True, quotes=()):
    rows = [
        LabelRow(
            filename="a.pdf",
            expected_kind="new_angle",
            actual_kind="new_angle",
            match=True,
            notes=[],
        ),
        LabelRow(
            filename="b|c.pdf",
            expected_kind="adds_to",
            actual_kind=None,
            match=False,
            notes=["The paper was not saved."],
        ),
    ]
    labels = LabelResult(rows=rows, matched=1, total=2, rate=0.5, meets_target=meets)
    check = CountCheck(
        name="Total papers",
        expected="2",
        shown_in_view="2" if counts_ok else "3",
        shown_in_markdown="2",
        ok=counts_ok,
    )
    return EvalReport(
        settings={"model_name": "m", "thinking": True},
        outcomes=[
            PaperOutcome(filename="a.pdf", status="saved", paper_id=1),
            PaperOutcome(filename="b|c.pdf", status="failed", failure="It broke."),
        ],
        labels=labels,
        counts=CountResult(checks=[check], ok=counts_ok),
        quotes=list(quotes),
        checklist_path="eval-data/quote-checklist.md",
        checklist_entries=3,
        timing=TimingSummary(per_step={}, per_paper={}, skipped_lines=2),
    )


def test_the_report_states_settings_results_and_the_target():
    text = render_report(make_report(meets=False))
    assert "- thinking: True" in text and "- model_name: m" in text
    assert "failed: It broke." in text
    assert "Agreement: 1 of 2 (50%). This does not meet the 80% target." in text
    assert "b/c.pdf" in text and "| yes |" in text and "| no |" in text
    assert "3 verified quotes are listed in `eval-data/quote-checklist.md`" in text
    assert "2 unreadable timing lines skipped." in text
    assert "Every count matches the saved collection." in text
    assert "No mismatches" in text


def test_the_report_lists_count_and_quote_problems():
    mismatch = QuoteMismatch(
        paper_id=1,
        display_name="Paper 1",
        quote_index=0,
        kind="page_differs",
        detail="saved page 2, tracker.md says 3",
    )
    text = render_report(make_report(meets=True, counts_ok=False, quotes=[mismatch]))
    assert "This meets the 80% target." in text
    assert "Some counts do not match:" in text
    assert "- Total papers: expected 2, tracker view 3, tracker.md 2" in text
    assert "- Paper 1, quote 1: page_differs. saved page 2, tracker.md says 3" in text


def test_the_checklist_result_text():
    done = ChecklistResult(
        found=2, not_found=0, unmarked=0, unrecognized=0, total=2, complete=True
    )
    assert "All verified quotes were confirmed" in render_checklist_result(done)
    short = ChecklistResult(
        found=1, not_found=0, unmarked=1, unrecognized=0, total=2, complete=False
    )
    text = render_checklist_result(short)
    assert "- Found: 1 of 2" in text and "SC-2 is not met yet" in text
    empty = ChecklistResult(
        found=0, not_found=0, unmarked=0, unrecognized=0, total=0, complete=False
    )
    assert "no verified quotes to check" in render_checklist_result(empty)
