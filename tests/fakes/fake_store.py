"""contract-test store. no disk i/o, crash recovery, export or coverage computation.

unsupported operational/file methods raise notimplementedfeature explicitly.
similarity uses cosine over supplied vectors, never model inference.
"""

from copy import deepcopy
import math
from research_tracker.errors import NotImplementedFeature
from research_tracker.models import PaperDraft, PaperRecord, Passage, Section, Tracker
from research_tracker.model_client.base import validate_vectors


def _cosine(a, b):
    if len(a) != len(b):
        raise ValueError("query dimension does not match saved vectors")
    dot = 0.0
    left = 0.0
    right = 0.0
    for first, second in zip(a, b):
        dot += first * second
        left += first * first
        right += second * second
    denominator = math.sqrt(left * right)
    if denominator == 0:
        return 0.0
    return dot / denominator


class FakeTrackerStore:
    def __init__(self):
        self._tracker = None
        self._papers = {}
        self._drafts = {}
        self._sections = {}
        self.fail_before_commit = False

    def create_tracker(self, question):
        if self._tracker is not None:
            raise ValueError("only one tracker is supported")
        self._tracker = Tracker(tracker_id=1, question=question)
        return 1

    def get_tracker(self):
        return deepcopy(self._tracker)

    def _require(self, tracker_id):
        if self._tracker is None or self._tracker.tracker_id != tracker_id:
            raise ValueError("tracker does not exist")

    def get_tracker_by_id(self, tracker_id):
        if self._tracker is None or self._tracker.tracker_id != tracker_id:
            return None
        return self.get_tracker()

    def list_papers(self, tracker_id):
        self._require(tracker_id)
        return deepcopy(list(self._papers.values()))

    def list_sections(self, tracker_id):
        self._require(tracker_id)
        return deepcopy(list(self._sections.values()))

    def paper_count(self, tracker_id):
        return len(self.list_papers(tracker_id))

    def paper_exists(self, tracker_id, sha256):
        self._require(tracker_id)
        for draft in self._drafts.values():
            if draft.extracted.sha256 == sha256:
                return True
        return False

    def get_paper(self, paper_id):
        return deepcopy(self._papers.get(paper_id))

    def get_pages(self, paper_id):
        if paper_id not in self._drafts:
            raise ValueError("paper does not exist")
        return list(self._drafts[paper_id].extracted.pages)

    def relevant_paper_ids(self, tracker_id):
        paper_ids = set()
        for paper in self.list_papers(tracker_id):
            if paper.primary_section_id is not None:
                paper_ids.add(paper.paper_id)
        return paper_ids

    def _copy_draft(self, draft):
        # pdf bytes are excluded from ordinary record serialization.
        data = draft.model_dump()
        data["extracted"]["data"] = draft.extracted.data
        return PaperDraft.model_validate(data)

    def _check_chunks(self, draft):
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
            text = page[chunk.start_offset : chunk.end_offset]
            if text != chunk.text:
                raise ValueError("chunk does not resolve to source page span")
            chunks[chunk.chunk_id] = chunk
        return chunks

    def _place(self, label, update, sections):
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
        sections[primary].summary = update.section_summary
        return primary

    def _check_targets(self, label, primary):
        for section_id in label.related_section_ids:
            if section_id not in self._sections:
                raise ValueError("secondary section does not exist")
        if label.kind != "redundant":
            return
        target = self._papers.get(label.redundant_with_paper_id)
        if target is None or target.primary_section_id != primary:
            raise ValueError(
                "redundant target must be a committed relevant paper in the section"
            )

    def _resolve_ref(self, reference, paper_id, chunks):
        if reference.paper_id == "NEW":
            chunk = chunks.get(reference.chunk_id)
            if chunk is None or chunk.pdf_page != reference.pdf_page:
                raise ValueError("NEW citation does not resolve")
            return reference.model_copy(update={"paper_id": paper_id})
        passage = self.get_passage(reference.paper_id, reference.chunk_id)
        if passage is None or passage.pdf_page != reference.pdf_page:
            raise ValueError("saved citation does not resolve")
        target = self._papers[reference.paper_id]
        if target.primary_section_id is None:
            raise ValueError("saved citation must use committed relevant evidence")
        return reference

    def _resolve_refs(self, references, paper_id, chunks):
        resolved = []
        for reference in references:
            resolved.append(self._resolve_ref(reference, paper_id, chunks))
        return resolved

    def _resolve_draft(self, draft, paper_id, chunks):
        for finding in draft.card.findings:
            finding.passages = self._resolve_refs(finding.passages, paper_id, chunks)
        label = draft.classification
        label.citations = self._resolve_refs(label.citations, paper_id, chunks)
        update = draft.tracker_update
        update.citations = self._resolve_refs(update.citations, paper_id, chunks)
        return draft

    def commit(self, tracker_id, draft):
        self._require(tracker_id)
        draft = self._copy_draft(draft)
        if self.paper_count(tracker_id) >= 10:
            raise ValueError("paper limit reached")
        if self.paper_exists(tracker_id, draft.extracted.sha256):
            raise ValueError("duplicate PDF")
        chunks = self._check_chunks(draft)
        paper_id = max(self._papers, default=0) + 1
        sections = deepcopy(self._sections)
        primary = self._place(draft.classification, draft.tracker_update, sections)
        self._check_targets(draft.classification, primary)
        draft = self._resolve_draft(draft, paper_id, chunks)
        record = PaperRecord(
            paper_id=paper_id,
            display_name=draft.card.title or draft.extracted.original_filename,
            original_filename=draft.extracted.original_filename,
            card=draft.card,
            classification=draft.classification,
            primary_section_id=primary,
        )
        if self.fail_before_commit:
            raise RuntimeError("injected precommit failure")
        tracker = self._tracker.model_copy(
            update={"overview": draft.tracker_update.overview}
        )
        papers = dict(self._papers)
        papers[paper_id] = record
        drafts = dict(self._drafts)
        drafts[paper_id] = draft
        # u5 must provide real recovery. this fake only publishes a validated snapshot.
        self._tracker = tracker
        self._sections = sections
        self._papers = papers
        self._drafts = drafts
        return deepcopy(record)

    def get_passage(self, paper_id, chunk_id):
        draft = self._drafts.get(paper_id)
        if draft is None:
            return None
        for chunk in draft.chunks:
            if chunk.chunk_id == chunk_id:
                return Passage(
                    paper_id=paper_id,
                    chunk_id=chunk_id,
                    pdf_page=chunk.pdf_page,
                    display_name=self._papers[paper_id].display_name,
                    text=chunk.text,
                )
        return None

    def similar_cards(self, embedding, allowed, k):
        eligible = self.relevant_paper_ids(1) & allowed
        ranked = []
        for paper_id in eligible:
            score = _cosine(embedding, self._drafts[paper_id].card_embedding)
            ranked.append((-score, paper_id))
        ranked.sort()
        papers = []
        for score, paper_id in ranked[: max(0, k)]:
            papers.append(deepcopy(self._papers[paper_id]))
        return papers

    def _rank_passages(self, paper_id, embedding):
        draft = self._drafts[paper_id]
        ranked = []
        for chunk, vector in zip(draft.chunks, draft.chunk_embeddings):
            score = _cosine(embedding, vector)
            ranked.append((-score, paper_id, chunk.chunk_id))
        return ranked

    def search_passages(self, embedding, allowed, k):
        eligible = self.relevant_paper_ids(1) & allowed
        ranked = []
        for paper_id in eligible:
            ranked.extend(self._rank_passages(paper_id, embedding))
        ranked.sort()
        passages = []
        for score, paper_id, chunk_id in ranked[: max(0, k)]:
            passages.append(self.get_passage(paper_id, chunk_id))
        return passages

    def tracker_view(self, tracker_id):
        raise NotImplementedFeature(
            "Tracker view and coverage are implemented in U4/U5."
        )

    def pdf_path(self, paper_id):
        raise NotImplementedFeature("The in-memory fake has no PDF paths.")

    def write_tracker_md(self, tracker_id):
        raise NotImplementedFeature("Markdown export is implemented in U4/U5.")

    def cleanup_uncommitted(self):
        raise NotImplementedFeature(
            "Real interrupted-write recovery is implemented in U5."
        )

    def start_job(self, tracker_id, sha256, original_filename):
        raise NotImplementedFeature("Operational jobs are implemented in U4/U5.")

    def finish_job(self, job_id):
        raise NotImplementedFeature("Operational jobs are implemented in U4/U5.")

    def list_notices(self, tracker_id):
        raise NotImplementedFeature("Operational notices are implemented in U5.")

    def dismiss_notice(self, notice_id):
        raise NotImplementedFeature("Operational notices are implemented in U5.")

    def append_timing(self, record):
        raise NotImplementedFeature("Timing persistence is implemented in U4/U5.")
