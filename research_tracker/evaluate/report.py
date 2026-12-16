from pathlib import Path
from research_tracker.evaluate.checks import CountResult, QuoteMismatch
from research_tracker.evaluate.labels import TARGET_RATE, LabelResult
from research_tracker.models import Record
from research_tracker.timing import read_records

NO_PAPER = "(no paper)"


class PaperOutcome(Record):
    filename: str
    status: str
    paper_id: int | None = None
    failure: str | None = None


class StepStats(Record):
    count: int
    average: float
    longest: float


class TimingSummary(Record):
    per_step: dict[str, StepStats]
    per_paper: dict[str, float]
    skipped_lines: int


class EvalReport(Record):
    settings: dict[str, str | int | float | bool]
    outcomes: list[PaperOutcome]
    labels: LabelResult
    counts: CountResult
    quotes: list[QuoteMismatch]
    checklist_path: str
    checklist_entries: int
    timing: TimingSummary


def timing_summary(timing_log: Path) -> TimingSummary:
    records, skipped = read_records(timing_log)
    seconds: dict[str, list[float]] = {}
    per_paper: dict[str, float] = {}
    for record in records:
        seconds.setdefault(record.step, []).append(record.elapsed_seconds)
        label = record.paper_label or NO_PAPER
        per_paper[label] = per_paper.get(label, 0.0) + record.elapsed_seconds
    per_step = {}
    for step, values in seconds.items():
        per_step[step] = StepStats(
            count=len(values), average=sum(values) / len(values), longest=max(values)
        )
    return TimingSummary(per_step=per_step, per_paper=per_paper, skipped_lines=skipped)


def cell(text: str) -> str:
    return " ".join(str(text).split()).replace("|", "/")


def render_report(report: EvalReport) -> str:
    out = ["# Evaluation report", "", "## Settings used", ""]
    for name, value in report.settings.items():
        out.append(f"- {name}: {value}")
    out += ["", "## Papers", "", "| Paper | Result |", "|---|---|"]
    for outcome in report.outcomes:
        result = "saved" if outcome.status == "saved" else f"failed: {outcome.failure}"
        out.append(f"| {cell(outcome.filename)} | {cell(result)} |")
    labels = report.labels
    percent = round(labels.rate * 100)
    verdict = "meets" if labels.meets_target else "does not meet"
    out += ["", "## Label agreement (SC-3)", ""]
    out += [
        "| Paper | Team label | App label | Match | Notes |",
        "|---|---|---|---|---|",
    ]
    for row in labels.rows:
        actual = row.actual_kind or "none"
        match = "yes" if row.match else "no"
        notes = cell(", ".join(row.notes))
        out.append(
            f"| {cell(row.filename)} | {row.expected_kind} | {actual} | {match} | {notes} |"
        )
    target = round(TARGET_RATE * 100)
    out += [
        "",
        f"Agreement: {labels.matched} of {labels.total} ({percent}%). "
        f"This {verdict} the {target}% target.",
    ]
    out += ["", "## Section counts and year range (SC-5)", ""]
    if report.counts.ok:
        out.append("Every count matches the saved collection.")
    else:
        out.append("Some counts do not match:")
    for check in report.counts.checks:
        if not check.ok:
            out.append(
                f"- {check.name}: expected {check.expected}, tracker view "
                f"{check.shown_in_view}, tracker.md {check.shown_in_markdown}"
            )
    out += ["", "## Stored quote check (FR-17.7)", ""]
    if not report.quotes:
        out.append("No mismatches between the saved data and tracker.md.")
    for item in report.quotes:
        out.append(
            f"- {item.display_name}, quote {item.quote_index + 1}: "
            f"{item.kind}. {item.detail}"
        )
    out += ["", "## Quote checklist (SC-2)", ""]
    out += [
        f"{report.checklist_entries} verified quotes are listed in "
        f"`{report.checklist_path}`. Open it with the app running on this data "
        "folder, tick each quote, then run `score-checklist` on the file."
    ]
    out += ["", "## Timing", ""]
    out += ["| Step | Runs | Average (s) | Longest (s) |", "|---|---|---|---|"]
    for step, stats in report.timing.per_step.items():
        out.append(
            f"| {step} | {stats.count} | {stats.average:.1f} | {stats.longest:.1f} |"
        )
    out += ["", "| Paper | Total (s) |", "|---|---|"]
    for name, total in report.timing.per_paper.items():
        out.append(f"| {cell(name)} | {total:.1f} |")
    if report.timing.skipped_lines:
        out += ["", f"{report.timing.skipped_lines} unreadable timing lines skipped."]
    return "\n".join(out) + "\n"


def render_checklist_result(result) -> str:
    out = [
        "# Quote checklist result (SC-2)",
        "",
        f"- Found: {result.found} of {result.total}",
        f"- Not found: {result.not_found}",
        f"- Unmarked: {result.unmarked}",
        f"- Entries not recognized: {result.unrecognized}",
    ]
    if result.total == 0:
        out.append("There are no verified quotes to check.")
    elif result.complete:
        out.append("All verified quotes were confirmed on their cited pages.")
    else:
        out.append("Not every verified quote was confirmed, so SC-2 is not met yet.")
    return "\n".join(out) + "\n"
