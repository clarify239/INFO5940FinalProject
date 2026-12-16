from research_tracker.models import Card, PaperRecord, Passage, PassageRef, Section
from research_tracker.model_client.base import Message
from research_tracker.quotes import SOURCE_RULE, source_block

FINDING_CHARS = 240
METHODS_CHARS = 300
PASSAGE_CHARS = 600
SUMMARY_CHARS = 300
REASON_CHARS = 300

RELEVANCE_CRITERIA = (
    "A paper is relevant if at least one of its findings, methods or data directly "
    "addresses the research question or a clearly named part of it. Sharing a "
    "general field or keywords is not enough. If the card does not show a direct "
    "connection, choose Not relevant or relevance unclear. Judge each paper on its "
    "own card, not on its similarity to other papers. Say agrees or contradicts "
    "only when the claims are comparable in methods, populations and conditions; "
    "otherwise say unclear. Describe the paper's place in the uploaded collection, "
    "not its quality or the state of the field."
)

LABELS = (
    "Labels:\n"
    "- new_angle: the paper starts a new section for a subtopic, method or "
    "viewpoint not covered by existing sections. Give new_section_name: a broad "
    "name of 2 to 6 words for the subtopic, method or viewpoint, such as "
    "'Sleep and memory' or 'Survey measurement methods'. Never name a single "
    "paper's result.\n"
    "- adds_to: the paper adds evidence to an existing section. Give section_id "
    "and relationship: agrees, contradicts, extends or unclear.\n"
    "- redundant: the paper repeats a saved paper's relevant findings with no new "
    "population, method, condition or independent dataset. Give "
    "redundant_with_paper_id.\n"
    "- not_relevant: no established connection to the research question."
)

FIRST_LABELS = (
    "Labels:\n"
    "- new_angle: the paper is relevant and starts the first section. Give "
    "new_section_name: a broad name of 2 to 6 words for the subtopic, method or "
    "viewpoint, such as 'Sleep and memory' or 'Survey measurement methods'. "
    "Never name a single paper's result.\n"
    "- not_relevant: no established connection to the research question."
)

SHAPE = (
    "The classification is one JSON object with these keys: kind, section_id, "
    "new_section_name, redundant_with_paper_id, relationship, "
    "related_section_ids, reason, citations. Use null for keys the label does not "
    "use. related_section_ids lists up to 2 other existing sections the paper "
    "also relates to, or is empty. reason is one sentence. citations lists 1 to 6 "
    'passages as {"paper_id": 3, "chunk_id": "p2-c1"}, using "NEW" as the '
    "paper_id of the new paper. Cite only passages shown to you, written as "
    "[paper_id/chunk_id]. Adds_to and redundant labels cite at least one passage "
    "of the new paper and one of the saved paper or section compared. New_angle "
    "and not_relevant labels cite only the new paper."
)

FIRST_SYSTEM = (
    SOURCE_RULE
    + "\n\nYou label a research paper for a student's research tracker. The "
    "tracker has no sections yet.\n\n"
    + RELEVANCE_CRITERIA
    + "\n\n"
    + FIRST_LABELS
    + "\n\n"
    + SHAPE
)

LOOP_SYSTEM = (
    SOURCE_RULE
    + "\n\nYou compare a new research paper with the papers already saved in a "
    "student's research tracker and give it exactly one label. You may call the "
    "listed read-only tools to get more evidence.\n\n"
    + RELEVANCE_CRITERIA
    + "\n\n"
    + LABELS
    + "\n\n"
    + SHAPE
    + "\n\nCall at least one tool before you label the paper. When you are "
    "ready, reply with only the JSON and no tool calls."
)

FINAL_SYSTEM = (
    SOURCE_RULE
    + "\n\nYou compare a new research paper with the papers already saved in a "
    "student's research tracker and give it exactly one label, using only the "
    "evidence below.\n\n" + RELEVANCE_CRITERIA + "\n\n" + LABELS + "\n\n" + SHAPE
)

UNUSABLE = "Your last reply could not be used"
NEXT = "Call a listed tool, or reply with only the classification JSON."

REASONS = {
    "bad_json": "it was not valid classification JSON",
    "wrong_kind": "that label is not allowed here",
    "no_citations": "it needs 1 to 6 citations",
    "unseen_citation": "it cited a passage you were not shown. Cite only passages "
    "from the cards and tool results above",
    "wrong_paper": "this label may cite only the new paper (paper_id NEW)",
    "bad_section_name": "the new section name must be a broad topic of 1 to 8 "
    "words, different from existing section names",
    "bad_section": "section_id must be one of the listed sections",
    "no_relationship": "an Adds to label needs a relationship of agrees, "
    "contradicts, extends or unclear",
    "missing_both_papers": "cite at least one passage from the new paper and one "
    "from the paper or section you compared it with",
    "bad_target": "redundant_with_paper_id must be a saved paper listed above",
    "bad_related": "related sections must be up to 2 different listed sections, "
    "not the primary one",
    "no_reason": "it needs a one-sentence reason",
    "no_lookup": "call at least one listed tool to check the evidence before "
    "giving the classification",
}


def reask(code: str | None) -> str:
    if code is None:
        return f"{UNUSABLE}. {NEXT}"
    return f"{UNUSABLE}: {REASONS[code]}. {NEXT}"


def cut(text: str, limit: int) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    piece = text[: limit - 1]
    if text[limit - 1] != " " and " " in piece:
        piece = piece.rsplit(" ", 1)[0]
    return piece.rstrip() + "\u2026"


def tag(reference: PassageRef) -> str:
    return f"[{reference.paper_id}/{reference.chunk_id} p.{reference.pdf_page}]"


def finding_lines(card: Card) -> list[str]:
    if not card.findings:
        return ["No findings. Reason: " + (card.no_findings_reason or "")]
    lines = ["Findings:"]
    for finding in card.findings:
        tags = " ".join(tag(reference) for reference in finding.passages)
        lines.append(f"- {tags} {cut(finding.text, FINDING_CHARS)}")
    return lines


def year_text(year: int | None) -> str:
    return str(year) if year is not None else "unavailable"


def new_card_view(card: Card) -> str:
    lines = [
        "Paper NEW (the new paper)",
        "Title: " + (card.title or "unavailable"),
        "Year: " + year_text(card.year),
        "Methods: " + cut(card.methods, METHODS_CHARS),
    ]
    lines.extend(finding_lines(card))
    return "\n".join(lines)


def seed_view(paper: PaperRecord, section_name: str) -> str:
    card = paper.card
    lines = [
        f"Paper {paper.paper_id}: {paper.display_name}",
        f"Section {paper.primary_section_id}: {section_name}",
        "Year: " + year_text(card.year),
        "Methods: " + cut(card.methods, METHODS_CHARS),
    ]
    lines.extend(finding_lines(card))
    return "\n".join(lines)


def section_list_view(sections: list[Section]) -> str:
    lines = []
    for section in sections:
        lines.append(f"Section {section.section_id}: {section.name}")
    return "\n".join(lines)


def passage_view(passage: Passage) -> str:
    return f"{tag(passage)} {passage.display_name}: {cut(passage.text, PASSAGE_CHARS)}"


def passages_view(passages: list[Passage]) -> str:
    return "\n\n".join(passage_view(passage) for passage in passages)


def question_part(question: str) -> str:
    return "Research question:\n" + source_block(question)


def first_messages(
    question: str, card: Card, question_passages: list[Passage]
) -> list[Message]:
    parts = [
        question_part(question),
        "New paper card:\n" + source_block(new_card_view(card)),
    ]
    if question_passages:
        parts.append(
            "Passages of the new paper closest to the research question:\n"
            + source_block(passages_view(question_passages))
        )
    parts.append("Label the new paper. Reply with only the classification JSON.")
    return [
        Message(role="system", content=FIRST_SYSTEM),
        Message(role="user", content="\n\n".join(parts)),
    ]


def context_parts(
    question: str,
    card: Card,
    sections: list[Section],
    seeds: list[str],
    question_passages: list[Passage],
) -> list[str]:
    parts = [
        question_part(question),
        "New paper card:\n" + source_block(new_card_view(card)),
        "Existing sections:\n" + source_block(section_list_view(sections)),
    ]
    if seeds:
        parts.append("Most similar saved papers:\n" + source_block("\n\n".join(seeds)))
    if question_passages:
        parts.append(
            "Passages of the new paper closest to the research question:\n"
            + source_block(passages_view(question_passages))
        )
    return parts


def loop_messages(
    question: str,
    card: Card,
    sections: list[Section],
    seeds: list[str],
    question_passages: list[Passage],
) -> list[Message]:
    parts = context_parts(question, card, sections, seeds, question_passages)
    parts.append(
        "Compare the new paper with the saved papers. First call at least one tool "
        "to check the evidence. When ready, reply with only the classification JSON "
        "and no tool calls."
    )
    return [
        Message(role="system", content=LOOP_SYSTEM),
        Message(role="user", content="\n\n".join(parts)),
    ]


def final_messages(
    question: str,
    card: Card,
    sections: list[Section],
    seeds: list[str],
    question_passages: list[Passage],
    retrieved: list[Passage],
) -> list[Message]:
    parts = context_parts(question, card, sections, seeds, question_passages)
    if retrieved:
        parts.append(
            "Evidence retrieved earlier, most recent first:\n"
            + source_block(passages_view(retrieved))
        )
    parts.append("Label the new paper. Reply with only the classification JSON.")
    return [
        Message(role="system", content=FINAL_SYSTEM),
        Message(role="user", content="\n\n".join(parts)),
    ]
