import re
from pathlib import Path
from typing import Literal
from research_tracker.export import one_line
from research_tracker.models import Nonblank, Record
from research_tracker.quotes import check_quote

COVERAGE_LINE = re.compile(r"^- (Total papers|Redundant papers): (\d+)$")
YEARS_LINE = re.compile(r"^- Publication years: (.+)$")
UNKNOWN_LINE = re.compile(r"^- Papers with unknown year: (\d+)$")
SECTION_LINE = re.compile(r"^  - (.*): (\d+)$")
FOOTNOTE = re.compile(r"^\[(\d+)\] (.*)$")
QUOTE_LINE = re.compile(r'^  - "(.*)" \[(\d+)\]$')
FOOTNOTE_BODY = re.compile(r'^(.*), PDF p\. (\d+): "(.*)$')
NOT_VERIFIED = '" Not verified'


class CountCheck(Record):
    name: Nonblank
    expected: str
    shown_in_view: str
    shown_in_markdown: str | None = None
    ok: bool


class CountResult(Record):
    checks: list[CountCheck]
    ok: bool


QuoteProblem = Literal[
    "flag_differs",
    "page_differs",
    "text_differs",
    "missing_in_markdown",
    "recheck_failed",
]


class QuoteMismatch(Record):
    paper_id: int
    display_name: str
    quote_index: int
    kind: QuoteProblem
    detail: str


def years_text(low, high) -> str:
    return "not known" if low is None else f"{low} to {high}"


def recount(papers, sections) -> dict[str, str]:
    # a plain recount that does not call compute_coverage, so it is a real check.
    values = {"Total papers": str(len(papers))}
    redundant = 0
    unknown = 0
    years = []
    per_section = {}
    for section in sections:
        per_section[section.section_id] = 0
    for paper in papers:
        if paper.classification.kind == "redundant":
            redundant += 1
        if paper.card.year is None:
            unknown += 1
        else:
            years.append(paper.card.year)
        if paper.primary_section_id is not None:
            per_section[paper.primary_section_id] += 1
    values["Redundant papers"] = str(redundant)
    values["Publication years"] = (
        years_text(min(years), max(years)) if years else "not known"
    )
    values["Papers with unknown year"] = str(unknown)
    for section in sections:
        count = per_section[section.section_id]
        values[f"Section {section.section_id}"] = f"{one_line(section.name)}: {count}"
    return values


def view_values(view) -> dict[str, str]:
    coverage = view.coverage
    values = {
        "Total papers": str(coverage.total_count),
        "Redundant papers": str(coverage.redundant_count),
        "Publication years": years_text(coverage.earliest_year, coverage.latest_year),
        "Papers with unknown year": str(coverage.unknown_year_count),
    }
    for section in view.sections:
        count = coverage.section_counts.get(section.section_id, 0)
        values[f"Section {section.section_id}"] = f"{one_line(section.name)}: {count}"
    return values


def markdown_values(text: str, sections) -> dict[str, str]:
    values = {}
    in_sections = False
    found = []
    for line in text.splitlines():
        if line.startswith("## ") and line != "## Coverage":
            in_sections = False
        if line == "- Papers per section:":
            in_sections = True
            continue
        match = COVERAGE_LINE.match(line)
        if match:
            values[match.group(1)] = match.group(2)
        match = YEARS_LINE.match(line)
        if match:
            values["Publication years"] = match.group(1)
        match = UNKNOWN_LINE.match(line)
        if match:
            values["Papers with unknown year"] = match.group(1)
        match = SECTION_LINE.match(line)
        if in_sections and match:
            found.append(f"{match.group(1)}: {match.group(2)}")
    for position, section in enumerate(sections):
        if position < len(found):
            values[f"Section {section.section_id}"] = found[position]
    return values


def count_check(store, tracker_id: int, tracker_md: Path | None = None) -> CountResult:
    papers = store.list_papers(tracker_id)
    sections = store.list_sections(tracker_id)
    expected = recount(papers, sections)
    shown = view_values(store.tracker_view(tracker_id))
    written = None
    if tracker_md is not None:
        written = markdown_values(tracker_md.read_text(encoding="utf-8"), sections)
    checks = []
    for name, value in expected.items():
        in_file = None if written is None else written.get(name, "missing")
        ok = shown.get(name) == value and (written is None or in_file == value)
        label = name
        if name.startswith("Section "):
            label = f"{name} count"
        checks.append(
            CountCheck(
                name=label,
                expected=value,
                shown_in_view=shown.get(name, "missing"),
                shown_in_markdown=in_file,
                ok=ok,
            )
        )
    return CountResult(checks=checks, ok=all(check.ok for check in checks))


def card_blocks(text: str) -> list[tuple[str, list[str]]]:
    blocks = []
    for line in text.split("\n## Footnotes")[0].splitlines():
        if line.startswith("#### "):
            blocks.append((line[5:], []))
        elif blocks and QUOTE_LINE.match(line):
            blocks[-1][1].append(line)
    return blocks


def footnote_table(text: str) -> dict[int, str]:
    table = {}
    if "## Footnotes" not in text:
        return table
    for line in text.split("## Footnotes", 1)[1].splitlines():
        match = FOOTNOTE.match(line)
        if match:
            table[int(match.group(1))] = match.group(2)
    return table


def split_footnote(body: str) -> tuple[int, str, bool] | None:
    match = FOOTNOTE_BODY.match(body)
    if match is None:
        return None
    page = int(match.group(2))
    rest = match.group(3)
    cut = rest.rfind(NOT_VERIFIED)
    if cut >= 0:
        return page, rest[:cut], True
    return page, rest[:-1] if rest.endswith('"') else rest, False


def stored_quote_check(
    store, tracker_id: int, tracker_md: Path, min_words: int = 8
) -> list[QuoteMismatch]:
    text = tracker_md.read_text(encoding="utf-8")
    blocks = card_blocks(text)
    used = set()
    notes = footnote_table(text)
    problems = []
    for paper in store.list_papers(tracker_id):
        name = paper.display_name
        found = None
        for position, (heading, lines) in enumerate(blocks):
            if position not in used and heading == one_line(name):
                used.add(position)
                found = lines
                break
        pages = store.get_pages(paper.paper_id)
        for index, quote in enumerate(paper.card.quotes):

            def problem(kind, detail):
                problems.append(
                    QuoteMismatch(
                        paper_id=paper.paper_id,
                        display_name=name,
                        quote_index=index,
                        kind=kind,
                        detail=detail,
                    )
                )

            again = check_quote(quote.text, pages, quote.pdf_page, min_words)
            if again != quote.status:
                problem(
                    "recheck_failed",
                    f"the saved status is {quote.status} but the check says {again}",
                )
            if found is None or index >= len(found):
                problem("missing_in_markdown", "the quote is not in tracker.md")
                continue
            number = int(QUOTE_LINE.match(found[index]).group(2))
            parsed = split_footnote(notes.get(number, ""))
            if parsed is None:
                problem("missing_in_markdown", f"footnote [{number}] is missing")
                continue
            page, shown_text, warned = parsed
            if page != quote.pdf_page:
                problem(
                    "page_differs",
                    f"saved page {quote.pdf_page}, tracker.md says {page}",
                )
            if shown_text != one_line(quote.text):
                problem("text_differs", "the quote text in tracker.md is different")
            if warned == (quote.status == "verified"):
                problem(
                    "flag_differs",
                    f"saved status {quote.status}, tracker.md "
                    + ("marks it Not verified" if warned else "marks it verified"),
                )
    return problems
