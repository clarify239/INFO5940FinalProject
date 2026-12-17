from research_tracker.export import NO_PASSAGE, cited_passages, label_text
from research_tracker.models import TrackerView
from research_tracker.storage.rules import citation_tag


STEP_LABELS = {
    "indexing": "Indexing text",
    "writing_card": "Writing card",
    "comparing": "Comparing with your tracker",
    "updating_tracker": "Updating tracker",
    "saving": "Saving",
}


def group_evidence(paper, names: dict) -> list[tuple[int, str, list]]:
    """the label's citations grouped by paper (frontend-components.md §4, US-18).

    this paper's group comes first, then each other paper in paper-ID order,
    each with its display name. citations keep their order inside a group.
    """
    groups: dict = {}
    for ref in paper.classification.citations:
        groups.setdefault(ref.paper_id, []).append(ref)
    own = paper.paper_id
    order = sorted(groups, key=lambda paper_id: (paper_id != own, paper_id))
    return [
        (paper_id, names.get(paper_id, f"Paper {paper_id}"), groups[paper_id])
        for paper_id in order
    ]


def build_page_context(store, view: TrackerView, status) -> dict:
    passages = {}
    refs = cited_passages(view)
    for ref in refs:
        key = (ref.paper_id, ref.chunk_id)
        if key not in passages:
            passage = store.get_passage(ref.paper_id, ref.chunk_id)
            passages[key] = passage
    names = {
        paper.paper_id: paper.display_name for paper in view.papers + view.not_relevant
    }
    sections = {section.section_id: section.name for section in view.sections}
    newest = max(
        [paper.paper_id for paper in view.papers + view.not_relevant],
        default=None,
    )

    def citation_tag_for_ref(ref, passage):
        if ref.paper_id == "NEW":
            return f"(NEW, PDF p. {ref.pdf_page})"
        paper = store.get_paper(ref.paper_id)
        if paper is None:
            return f"(unavailable, PDF p. {ref.pdf_page})"
        return citation_tag(paper, ref.pdf_page)

    return {
        "view": view,
        "passages": passages,
        "names": names,
        "sections": sections,
        "newest": newest,
        "status": status,
        "citation_tag": citation_tag_for_ref,
        "evidence_groups": lambda paper: group_evidence(paper, names),
        "label_text": label_text,
        "no_passage": NO_PASSAGE,
    }
