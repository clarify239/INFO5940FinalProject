from research_tracker.models import PaperRecord, Passage, PassageRef, TrackerView
from research_tracker.quotes import card_note, quote_warning

PASSAGE_CHARS = 600
UNAVAILABLE = "unavailable"
SCOPE_NOTE = "These assessments cover only the uploaded papers, not the research field."
NO_PASSAGE = "Passage text unavailable."


def one_line(text: str) -> str:
    # a stray line break must never start a heading or a list item.
    return " ".join(text.split())


def cut(text: str, limit: int) -> str:
    text = one_line(text)
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "..."


class Footnotes:
    def __init__(self, names: dict[int, str], passages: dict) -> None:
        self.names = names
        self.passages = passages
        self.numbers: dict[tuple, int] = {}
        self.lines: list[str] = []
        self.refs: list[PassageRef] = []

    def name_of(self, paper_id) -> str:
        return self.names.get(paper_id, f"paper {paper_id}")

    def passage(self, ref: PassageRef) -> int:
        if ref.paper_id == "NEW":
            raise ValueError("a saved tracker cannot cite the new paper")
        key = (ref.paper_id, ref.chunk_id)
        if key in self.numbers:
            return self.numbers[key]
        found = self.passages.get(key)
        text = cut(found.text, PASSAGE_CHARS) if found else NO_PASSAGE
        name = found.display_name if found else self.name_of(ref.paper_id)
        line = f'{name}, PDF p. {ref.pdf_page}: "{text}"'
        self.refs.append(ref)
        return self.add(key, line)

    def quote(self, paper: PaperRecord, index: int) -> int:
        key = (paper.paper_id, "quote", index)
        if key in self.numbers:
            return self.numbers[key]
        quote = paper.card.quotes[index]
        line = (
            f'{paper.display_name}, PDF p. {quote.pdf_page}: "{one_line(quote.text)}"'
        )
        warning = quote_warning(quote, paper.display_name)
        if warning is not None:
            line += " " + one_line(warning)
        return self.add(key, line)

    def add(self, key: tuple, line: str) -> int:
        number = len(self.lines) + 1
        self.numbers[key] = number
        self.lines.append(f"[{number}] {line}")
        return number


def marks(numbers: list[int]) -> str:
    unique = []
    for number in numbers:
        if number not in unique:
            unique.append(number)
    return "".join(f" [{number}]" for number in unique)


def label_text(paper: PaperRecord, sections: dict, names: dict) -> str:
    label = paper.classification
    if label.kind == "new_angle":
        return "New angle (started this section)"
    if label.kind == "adds_to":
        section = sections.get(label.section_id, f"section {label.section_id}")
        return f"Adds to {section} ({label.relationship})"
    if label.kind == "redundant":
        target = names.get(label.redundant_with_paper_id)
        target = target or f"paper {label.redundant_with_paper_id}"
        return f"Redundant with {target}"
    return "Not relevant or relevance unclear"


def render_card(paper: PaperRecord, notes: Footnotes, sections: dict) -> list[str]:
    card = paper.card
    label = paper.classification
    authors = ", ".join(card.authors) if card.authors else UNAVAILABLE
    year = UNAVAILABLE if card.year is None else str(card.year)
    out = [
        f"#### {one_line(paper.display_name)}",
        "",
        f"- Title: {one_line(card.title) if card.title else UNAVAILABLE}",
        f"- Authors: {one_line(authors)}",
        f"- Year: {year}",
        f"- Methods: {one_line(card.methods)}",
        f"- Limitations: {one_line(card.limitations)}",
    ]
    if card.findings:
        out.append("- Findings:")
        for finding in card.findings:
            numbers = []
            for ref in finding.passages:
                numbers.append(notes.passage(ref))
            out.append(f"  - {one_line(finding.text)}{marks(numbers)}")
    else:
        out.append(f"- Findings: none. {one_line(card.no_findings_reason or '')}")
    out.append("- Quotes:")
    for index, quote in enumerate(card.quotes):
        number = notes.quote(paper, index)
        out.append(f'  - "{one_line(quote.text)}" [{number}]')
        warning = quote_warning(quote, paper.display_name)
        if warning is not None:
            out.append(f"    {one_line(warning)}")
    note = card_note(card)
    if note is not None:
        out.append(f"- Note: {note}")
    out.append(f"- Label: {label_text(paper, sections, notes.names)}")
    numbers = []
    for ref in label.citations:
        numbers.append(notes.passage(ref))
    out.append(f"- Reason: {one_line(label.reason)}{marks(numbers)}")
    if label.related_section_ids:
        related = []
        for section_id in label.related_section_ids:
            related.append(sections.get(section_id, f"section {section_id}"))
        out.append("- Related sections: " + ", ".join(related))
    out.append("")
    return out


def coverage_lines(view: TrackerView) -> list[str]:
    coverage = view.coverage
    if coverage.earliest_year is None:
        years = "not known"
    else:
        years = f"{coverage.earliest_year} to {coverage.latest_year}"
    out = [
        f"- Total papers: {coverage.total_count}",
        f"- Redundant papers: {coverage.redundant_count}",
        f"- Publication years: {years}",
        f"- Papers with unknown year: {coverage.unknown_year_count}",
        "- Papers per section:",
    ]
    for section in view.sections:
        count = coverage.section_counts.get(section.section_id, 0)
        out.append(f"  - {one_line(section.name)}: {count}")
    return out


def build(view: TrackerView, passages: dict) -> tuple[str, list[PassageRef]]:
    names = {}
    for paper in view.papers + view.not_relevant:
        names[paper.paper_id] = paper.display_name
    sections = {}
    for section in view.sections:
        sections[section.section_id] = one_line(section.name)
    notes = Footnotes(names, passages)
    tracker = view.tracker
    out = [f"# {one_line(tracker.question)}", "", SCOPE_NOTE, ""]
    out += ["## Overview", "", one_line(tracker.overview) or "No overview yet.", ""]
    out += ["## Coverage", ""] + coverage_lines(view) + [""]
    out += ["## Sections", ""]
    for section in view.sections:
        count = view.coverage.section_counts.get(section.section_id, 0)
        noun = "paper" if count == 1 else "papers"
        out += [f"### {one_line(section.name)} ({count} {noun})", ""]
        out += [one_line(section.summary) or "No summary yet.", ""]
        for paper in view.papers:
            if paper.primary_section_id == section.section_id:
                out += render_card(paper, notes, sections)
    out += ["## Not relevant or relevance unclear", ""]
    if view.not_relevant:
        for paper in view.not_relevant:
            out += render_card(paper, notes, sections)
    else:
        out += ["None.", ""]
    out += ["## Footnotes", ""]
    out += notes.lines or ["None."]
    return "\n".join(out) + "\n", notes.refs


def cited_passages(view: TrackerView) -> list[PassageRef]:
    return build(view, {})[1]


def render_markdown(view: TrackerView, passages: dict[tuple[int, str], Passage]) -> str:
    return build(view, passages)[0]
