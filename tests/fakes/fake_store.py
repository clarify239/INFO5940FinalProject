from copy import deepcopy
import math
from research_tracker.errors import NotImplementedFeature
from research_tracker.models import Notice, PaperDraft, PaperRecord, Passage, Tracker
from research_tracker.storage import rules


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
        self._jobs = {}
        self._next_job = 1
        self.timings = []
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

    def commit(self, tracker_id, draft):
        self._require(tracker_id)
        draft = self._copy_draft(draft)
        if self.paper_count(tracker_id) >= 10:
            raise ValueError("paper limit reached")
        if self.paper_exists(tracker_id, draft.extracted.sha256):
            raise ValueError("duplicate PDF")
        chunks = rules.check_chunks(draft)
        paper_id = max(self._papers, default=0) + 1
        sections = deepcopy(self._sections)
        primary = rules.place(draft.classification, draft.tracker_update, sections)
        rules.check_targets(draft.classification, primary, self._sections, self._papers)
        draft = rules.resolve_draft(
            draft, paper_id, chunks, self.get_passage, self._papers
        )
        record = PaperRecord(
            paper_id=paper_id,
            display_name=rules.display_name(
                draft.card, draft.extracted.original_filename
            ),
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
        self._require(tracker_id)
        return rules.build_tracker_view(
            self.get_tracker(),
            self.list_sections(tracker_id),
            self.list_papers(tracker_id),
            self.list_notices(tracker_id),
        )

    def pdf_path(self, paper_id):
        raise NotImplementedFeature("The in-memory fake has no PDF paths.")

    def write_tracker_md(self, tracker_id):
        raise NotImplementedFeature("The in-memory fake writes no files.")

    def cleanup_uncommitted(self):
        # nothing in the fake is ever half saved, so only open jobs change.
        for job in self._jobs.values():
            if job["state"] == "open":
                job["state"] = "interrupted"
        return self._notices(None)

    def start_job(self, tracker_id, sha256, original_filename):
        self._require(tracker_id)
        job_id = self._next_job
        self._next_job += 1
        self._jobs[job_id] = {
            "tracker_id": tracker_id,
            "sha256": sha256,
            "original_filename": original_filename,
            "state": "open",
        }
        return job_id

    def finish_job(self, job_id):
        self._jobs.pop(job_id, None)

    def _notices(self, tracker_id):
        notices = []
        for job_id, job in sorted(self._jobs.items()):
            if job["state"] != "interrupted":
                continue
            if tracker_id is not None and job["tracker_id"] != tracker_id:
                continue
            notices.append(
                Notice(notice_id=job_id, original_filename=job["original_filename"])
            )
        return notices

    def list_notices(self, tracker_id):
        return self._notices(tracker_id)

    def dismiss_notice(self, notice_id):
        job = self._jobs.get(notice_id)
        if job is not None and job["state"] == "interrupted":
            del self._jobs[notice_id]

    def append_timing(self, record):
        self.timings.append(record)
