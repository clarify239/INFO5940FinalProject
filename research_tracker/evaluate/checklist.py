import re
from pathlib import Path
from urllib.parse import urlsplit
from research_tracker.export import one_line
from research_tracker.models import Record

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
HEADING = re.compile(r"^### \d+\. ")
MARKER = re.compile(r"^<!-- quote (\d+):(\d+) -->$")
BOX = re.compile(r"^- \[( |x|X)\] (found|not found)\s*$")


class ChecklistResult(Record):
    found: int
    not_found: int
    unmarked: int
    unrecognized: int
    total: int
    complete: bool


def check_base_url(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme != "http" or parts.hostname not in {
        "localhost",
        "127.0.0.1",
        "::1",
    }:
        raise ValueError("The checklist links must point at this laptop (localhost).")
    return url.rstrip("/")


def write_checklist(
    store, tracker_id: int, path: Path, base_url: str = DEFAULT_BASE_URL
) -> int:
    base = check_base_url(base_url)
    lines = [
        "# Quote checklist",
        "",
        "Start the app with `RESEARCH_TRACKER_DATA_DIR=eval-data` so the links open these papers. "
        "Open each link, look at the cited PDF page, and tick found if the quote "
        "is on that page, or not found if it is not. Leave an entry blank only if "
        "you did not check it.",
        "",
    ]
    count = 0
    for paper in sorted(store.list_papers(tracker_id), key=lambda p: p.paper_id):
        for index, quote in enumerate(paper.card.quotes):
            if quote.status != "verified":
                continue
            count += 1
            link = f"{base}/papers/{paper.paper_id}/pdf#page={quote.pdf_page}"
            lines += [
                f"### {count}. {one_line(paper.display_name)} "
                f"(paper {paper.paper_id}), PDF p. {quote.pdf_page}",
                f"<!-- quote {paper.paper_id}:{index} -->",
                f'Quote: "{one_line(quote.text)}"',
                f"Open: [PDF page {quote.pdf_page}]({link})",
                "- [ ] found",
                "- [ ] not found",
                "",
            ]
    path.write_text("\n".join(lines), encoding="utf-8")
    return count


def entries_of(text: str) -> list[list[str]]:
    entries = []
    for line in text.splitlines():
        if HEADING.match(line):
            entries.append([line])
        elif entries:
            entries[-1].append(line)
    return entries


def score_checklist(path: Path) -> ChecklistResult:
    found = 0
    not_found = 0
    unmarked = 0
    unrecognized = 0
    entries = entries_of(path.read_text(encoding="utf-8"))
    for entry in entries:
        if not any(MARKER.match(line) for line in entry):
            unrecognized += 1
            continue
        ticked = []
        for line in entry:
            match = BOX.match(line)
            if match and match.group(1) != " ":
                ticked.append(match.group(2))
        if ticked == ["found"]:
            found += 1
        elif ticked == ["not found"]:
            not_found += 1
        else:
            unmarked += 1
    total = len(entries)
    return ChecklistResult(
        found=found,
        not_found=not_found,
        unmarked=unmarked,
        unrecognized=unrecognized,
        total=total,
        complete=total > 0 and found == total and unrecognized == 0,
    )
