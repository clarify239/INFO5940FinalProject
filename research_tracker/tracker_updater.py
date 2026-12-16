import re
from research_tracker.cards import shorten
from research_tracker.errors import StepFailed
from research_tracker.model_client.base import (
    Message,
    ModelClient,
    chat_payload,
    estimate_tokens,
)
from research_tracker.models import Card, Classification, Section, TrackerUpdate
from research_tracker.quotes import SOURCE_RULE, source_block
from research_tracker.settings import Settings

SUMMARY_MAX_CHARS = 600
OVERVIEW_MAX_CHARS = 900
SUMMARY_VIEW_CHARS = 300
METHODS_VIEW_BYTES = 300
FINDING_VIEW_BYTES = 240
REASON_VIEW_BYTES = 300

SUMMARY_SYSTEM = (
    SOURCE_RULE
    + "\n\nYou write the summary of one section of a student's research tracker. "
    "Write 2 to 4 plain sentences, at most 600 characters, about what the papers "
    "in this section say about the research question. Say where papers agree or "
    "contradict only if the label below says so. Describe only the uploaded "
    "papers, not the research field. Do not give counts, and do not use lists, "
    "headings or JSON."
)

OVERVIEW_SYSTEM = (
    SOURCE_RULE
    + "\n\nYou write the overview of a student's research tracker: 3 to 5 plain "
    "sentences, at most 900 characters, that tell the reader what the uploaded "
    "papers say about the research question and where they agree, contradict or "
    "leave gaps. Describe only the uploaded papers, not the research field. Do "
    "not give paper counts or years. Do not use lists, headings or JSON."
)

LABEL_WORDS = {
    "new_angle": "the paper starts a new section",
    "adds_to": "the paper adds evidence to this section",
    "redundant": "the paper repeats a saved paper",
    "not_relevant": "the paper is not relevant",
}

LIST_LINE = re.compile(r"^(#|-|\*|\d+[.)]\s)")
MARKERS = ("<<<SOURCE>>>", "<<<END_SOURCE>>>")


class UpdateKeep:
    """holds a summary that already passed its checks, for a rerun of the step."""

    def __init__(self) -> None:
        self.summary: str | None = None


def check_text(content: str | None, limit: int, what: str) -> str:
    failure = StepFailed(f"The tracker {what} could not be written.")
    if content is None:
        raise failure
    text = content.strip()
    if not text:
        raise failure
    if text.startswith(("{", "[", "```")):
        raise failure
    for marker in MARKERS:
        if marker in text:
            raise failure
    for line in text.splitlines():
        if LIST_LINE.match(line.lstrip()):
            raise failure
    text = " ".join(text.split())
    if len(text) > limit:
        raise failure
    return text


def fits(messages: list[Message], settings: Settings) -> bool:
    payload = chat_payload(settings, messages)
    return estimate_tokens(payload) <= settings.input_budget


def card_view(card: Card, finding_count: int) -> str:
    year = "unavailable" if card.year is None else str(card.year)
    lines = [
        f"Title: {card.title or 'unavailable'}",
        f"Year: {year}",
        "Methods: " + shorten(card.methods, METHODS_VIEW_BYTES),
    ]
    if card.findings:
        lines.append("Findings:")
        for finding in card.findings[:finding_count]:
            lines.append("- " + shorten(finding.text, FINDING_VIEW_BYTES))
    else:
        lines.append("No findings: " + (card.no_findings_reason or ""))
    return "\n".join(lines)


def label_view(label: Classification) -> str:
    text = "Label: " + LABEL_WORDS[label.kind]
    if label.relationship is not None:
        text += f" (the papers {label.relationship})"
    text += "\nReason: " + shorten(label.reason, REASON_VIEW_BYTES)
    return text


def summary_messages(
    question: str,
    name: str,
    current: str,
    card: Card,
    label: Classification,
    finding_count: int,
) -> list[Message]:
    body = (
        f"Research question: {question}\n"
        f"Section name: {name}\n"
        f"Current summary: {current or 'none yet'}\n\n"
        f"New paper:\n{card_view(card, finding_count)}\n{label_view(label)}"
    )
    return [
        Message(role="system", content=SUMMARY_SYSTEM),
        Message(role="user", content=source_block(body)),
    ]


def overview_messages(
    question: str,
    previous: str,
    card: Card,
    label: Classification,
    entries: list[tuple[str, str]],
    finding_count: int,
) -> list[Message]:
    sections = []
    for name, summary in entries:
        line = f"Section: {name}"
        if summary:
            line += f"\nSummary: {summary}"
        sections.append(line)
    body = (
        f"Research question: {question}\n"
        f"Previous overview: {previous or 'none yet'}\n\n"
        f"New paper:\n{card_view(card, finding_count)}\n{label_view(label)}\n\n"
        "Sections:\n" + "\n\n".join(sections)
    )
    return [
        Message(role="system", content=OVERVIEW_SYSTEM),
        Message(role="user", content=source_block(body)),
    ]


def fit_summary(question, name, current, card, label, settings) -> list[Message]:
    for count in range(len(card.findings), -1, -1):
        messages = summary_messages(question, name, current, card, label, count)
        if fits(messages, settings):
            return messages
    raise StepFailed("The tracker summary could not be written.")


def fit_overview(question, previous, card, label, entries, settings) -> list[Message]:
    # first cut summaries to nothing, oldest section first, then drop findings.
    total = len(card.findings)
    shown = list(entries)
    for blanked in range(len(entries) + 1):
        shown = []
        for position, (name, summary) in enumerate(entries):
            shown.append((name, "" if position < blanked else summary))
        messages = overview_messages(question, previous, card, label, shown, total)
        if fits(messages, settings):
            return messages
    for count in range(total - 1, -1, -1):
        messages = overview_messages(question, previous, card, label, shown, count)
        if fits(messages, settings):
            return messages
    raise StepFailed("The tracker overview could not be written.")


def ask_text(client: ModelClient, step: str, messages: list[Message]) -> str | None:
    return client.chat(step, messages).content


def plan_update(
    classification: Classification,
    card: Card,
    question: str,
    store,
    client: ModelClient,
    settings: Settings,
    kept: UpdateKeep | None = None,
) -> TrackerUpdate:
    tracker = store.get_tracker()
    sections = store.list_sections(tracker.tracker_id)
    by_id = {}
    for section in sections:
        by_id[section.section_id] = section
    kind = classification.kind
    if kind == "not_relevant":
        return TrackerUpdate(overview=tracker.overview)
    if kind == "redundant":
        target = target_section(by_id, classification.section_id)
        return TrackerUpdate(
            updated_section_id=target.section_id,
            section_summary=target.summary,
            overview=tracker.overview,
        )
    keep = kept if kept is not None else UpdateKeep()
    if kind == "new_angle":
        name = classification.new_section_name
        current = ""
    else:
        target = target_section(by_id, classification.section_id)
        name = target.name
        current = target.summary
    if keep.summary is None:
        messages = fit_summary(question, name, current, card, classification, settings)
        content = ask_text(client, "section_summary", messages)
        keep.summary = check_text(content, SUMMARY_MAX_CHARS, "summary")
    entries = overview_entries(sections, classification, name, keep.summary)
    messages = fit_overview(
        question, tracker.overview, card, classification, entries, settings
    )
    content = ask_text(client, "overview", messages)
    overview = check_text(content, OVERVIEW_MAX_CHARS, "overview")
    if kind == "new_angle":
        return TrackerUpdate(
            new_section=name, section_summary=keep.summary, overview=overview
        )
    return TrackerUpdate(
        updated_section_id=classification.section_id,
        section_summary=keep.summary,
        overview=overview,
    )


def target_section(by_id: dict[int, Section], section_id: int | None) -> Section:
    if section_id not in by_id:
        raise ValueError("the label names a section that does not exist")
    return by_id[section_id]


def overview_entries(sections, classification, name, summary) -> list[tuple[str, str]]:
    entries = []
    for section in sections:
        text = section.summary
        if section.section_id == classification.section_id:
            text = summary
        entries.append((section.name, shorten(text, SUMMARY_VIEW_CHARS)))
    if classification.kind == "new_angle":
        entries.append((name, shorten(summary, SUMMARY_VIEW_CHARS)))
    return entries
