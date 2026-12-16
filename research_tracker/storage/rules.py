"""rules both stores follow, kept pure so the fake and the real store cannot drift."""

from collections.abc import Callable, Mapping
import re
from research_tracker.coverage import compute_coverage
from research_tracker.model_client.base import validate_vectors
from research_tracker.models import (
    Card,
    Chunk,
    Classification,
    Notice,
    PaperDraft,
    PaperRecord,
    Passage,
    PassageRef,
    Section,
    Tracker,
    TrackerUpdate,
    TrackerView,
)

FILENAME_CHARS = 200
QUESTION_CHARS = 500
TAG_NAME_CHARS = 40
FALLBACK_FILENAME = "upload.pdf"
SUFFIXES = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv"}
CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f  ]")
ET_AL = re.compile(r"\bet\s+al\.?", re.IGNORECASE)

PassageLookup = Callable[[int, str], Passage | None]


def check_chunks(draft: PaperDraft) -> dict[str, Chunk]:
    vectors = list(draft.chunk_embeddings)
    vectors.append(draft.card_embedding)
    validate_vectors(vectors, len(draft.chunks) + 1)
    chunks = {}
    for chunk in draft.chunks:
        if chunk.chunk_id in chunks:
            raise ValueError("chunk IDs must be unique within a paper")
        if chunk.pdf_page > len(draft.extracted.pages):
            raise ValueError("chunk page does not exist")
        page = draft.extracted.pages[chunk.pdf_page - 1]
        if page[chunk.start_offset : chunk.end_offset] != chunk.text:
            raise ValueError("chunk does not resolve to source page span")
        chunks[chunk.chunk_id] = chunk
    return chunks


def place(
    label: Classification, update: TrackerUpdate, sections: dict[int, Section]
) -> int | None:
    """returns the primary section and changes `sections` in place. pass a copy."""
    primary = label.section_id
    if label.kind == "new_angle":
        if update.new_section != label.new_section_name:
            raise ValueError("new section update must match classification")
        if update.updated_section_id is not None:
            raise ValueError("a new angle cannot update an existing section")
        primary = max(sections, default=0) + 1
        sections[primary] = Section(
            section_id=primary,
            name=label.new_section_name,
            summary=update.section_summary,
        )
        return primary
    if label.kind == "not_relevant":
        if update.new_section is not None or update.updated_section_id is not None:
            raise ValueError("not-relevant paper cannot change a section")
        return None
    if primary not in sections:
        raise ValueError("primary section does not exist")
    if update.updated_section_id != primary or update.new_section is not None:
        raise ValueError("existing section update must match classification")
    sections[primary] = sections[primary].model_copy(
        update={"summary": update.section_summary}
    )
    return primary


def check_targets(
    label: Classification,
    primary: int | None,
    sections: Mapping[int, Section],
    papers: Mapping[int, PaperRecord],
) -> None:
    """`sections` and `papers` are the saved ones, from before this paper."""
    for section_id in label.related_section_ids:
        if section_id not in sections:
            raise ValueError("secondary section does not exist")
    if label.kind != "redundant":
        return
    target = papers.get(label.redundant_with_paper_id)
    if target is None or target.primary_section_id != primary:
        raise ValueError(
            "redundant target must be a committed relevant paper in the section"
        )


def resolve_ref(
    reference: PassageRef,
    paper_id: int,
    chunks: Mapping[str, Chunk],
    get_passage: PassageLookup,
    papers: Mapping[int, PaperRecord],
) -> PassageRef:
    if reference.paper_id == "NEW":
        chunk = chunks.get(reference.chunk_id)
        if chunk is None or chunk.pdf_page != reference.pdf_page:
            raise ValueError("NEW citation does not resolve")
        return reference.model_copy(update={"paper_id": paper_id})
    passage = get_passage(reference.paper_id, reference.chunk_id)
    if passage is None or passage.pdf_page != reference.pdf_page:
        raise ValueError("saved citation does not resolve")
    target = papers.get(reference.paper_id)
    if target is None or target.primary_section_id is None:
        raise ValueError("saved citation must use committed relevant evidence")
    return reference


def resolve_refs(
    references: list[PassageRef],
    paper_id: int,
    chunks: Mapping[str, Chunk],
    get_passage: PassageLookup,
    papers: Mapping[int, PaperRecord],
) -> list[PassageRef]:
    resolved = []
    for reference in references:
        resolved.append(resolve_ref(reference, paper_id, chunks, get_passage, papers))
    return resolved


def resolve_draft(
    draft: PaperDraft,
    paper_id: int,
    chunks: Mapping[str, Chunk],
    get_passage: PassageLookup,
    papers: Mapping[int, PaperRecord],
) -> PaperDraft:
    """changes `draft` in place and returns it. pass a copy."""
    for finding in draft.card.findings:
        finding.passages = resolve_refs(
            finding.passages, paper_id, chunks, get_passage, papers
        )
    label = draft.classification
    label.citations = resolve_refs(
        label.citations, paper_id, chunks, get_passage, papers
    )
    update = draft.tracker_update
    update.citations = resolve_refs(
        update.citations, paper_id, chunks, get_passage, papers
    )
    return draft


def display_name(card: Card, original_filename: str) -> str:
    return card.title or original_filename


def build_tracker_view(
    tracker: Tracker,
    sections: list[Section],
    papers: list[PaperRecord],
    notices: list[Notice],
) -> TrackerView:
    sections = sorted(sections, key=lambda section: section.section_id)
    papers = sorted(papers, key=lambda paper: paper.paper_id)
    relevant = []
    other = []
    for paper in papers:
        if paper.primary_section_id is None:
            other.append(paper)
        else:
            relevant.append(paper)
    return TrackerView(
        tracker=tracker,
        sections=sections,
        papers=relevant,
        not_relevant=other,
        coverage=compute_coverage(papers, sections),
        notices=notices,
    )


def clean_text(raw: str) -> str:
    """control characters become spaces, then the ends are trimmed."""
    return CONTROL.sub(" ", raw).strip()


def clean_filename(raw: str) -> str:
    name = re.split(r"[\\/]", raw)[-1]
    name = clean_text(name)[:FILENAME_CHARS].strip()
    return name or FALLBACK_FILENAME


def clean_question(raw: str) -> str:
    """the caller rejects an empty result or one over QUESTION_CHARS."""
    return clean_text(raw)


def surname(author: str) -> str:
    author = " ".join(ET_AL.sub(" ", author).split()).strip(" ,")
    if "," in author:
        return author.split(",", 1)[0].strip()
    words = author.split()
    while words and words[-1].lower() in SUFFIXES:
        words.pop()
    if not words:
        return ""
    return words[-1]


def citation_tag(paper: PaperRecord, pdf_page: int) -> str:
    card = paper.card
    name = ""
    if card.authors and card.year is not None:
        name = surname(card.authors[0])
        if name:
            name = f"{name} {card.year}"
    if not name:
        name = " ".join(paper.display_name.split())
        if len(name) > TAG_NAME_CHARS:
            name = name[: TAG_NAME_CHARS - 1].rstrip() + "…"
    return f"({name}, PDF p. {pdf_page})"
