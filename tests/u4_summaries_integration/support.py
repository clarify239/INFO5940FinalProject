import hashlib
import json
from pathlib import Path
from research_tracker.cards import batch_code
from research_tracker.coverage import compute_coverage
from research_tracker.errors import ExportUnavailable, ModelError
from research_tracker.export import cited_passages, render_markdown
from research_tracker.indexer import chunk_pages
from research_tracker.model_client.base import ModelReply, ToolCall
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.models import ExtractedPdf, TrackerView
from research_tracker.settings import load_settings
from research_tracker.timing import TIMING_LOG_NAME, format_record
from tests.fakes.fake_store import FakeTrackerStore
from tests.u2_paper_cards.conftest import PAGE_ONE, PAGE_THREE, PAGE_TWO, good_synthesis

QUESTION = "How does the timing of note review affect exam performance?"
PAGES = [PAGE_ONE, PAGE_TWO, PAGE_THREE]
SUMMARY = "Reviewing notes weekly helps students on the final exam."
OVERVIEW = "The papers suggest that regular review of notes helps exam results."


def settings():
    return load_settings(env_file=None)


class RecordingStore(FakeTrackerStore):
    """the u0 fake plus the jobs, timing and export methods u4 needs in tests."""

    def __init__(self, folder: Path):
        super().__init__()
        self.folder = folder
        self.timings = []
        self.jobs = {}
        self.finished = []
        self.exports = 0
        self.commits = 0
        self.fail_export = False

    def commit(self, tracker_id, draft):
        self.commits += 1
        return super().commit(tracker_id, draft)

    def start_job(self, tracker_id, sha256, original_filename):
        job_id = len(self.jobs) + 1
        self.jobs[job_id] = (tracker_id, sha256, original_filename)
        return job_id

    def finish_job(self, job_id):
        self.finished.append(job_id)

    def append_timing(self, record):
        self.timings.append(record)
        with (self.folder / TIMING_LOG_NAME).open("a", encoding="utf-8") as handle:
            handle.write(format_record(record) + "\n")

    def list_notices(self, tracker_id):
        return []

    def tracker_view(self, tracker_id):
        papers = self.list_papers(tracker_id)
        sections = self.list_sections(tracker_id)
        relevant = []
        other = []
        for paper in papers:
            if paper.primary_section_id is None:
                other.append(paper)
            else:
                relevant.append(paper)
        return TrackerView(
            tracker=self.get_tracker_by_id(tracker_id),
            sections=sections,
            papers=relevant,
            not_relevant=other,
            coverage=compute_coverage(papers, sections),
            notices=[],
        )

    def write_tracker_md(self, tracker_id):
        if self.fail_export:
            raise ExportUnavailable("the export failed")
        view = self.tracker_view(tracker_id)
        found = {}
        for ref in cited_passages(view):
            found[(ref.paper_id, ref.chunk_id)] = self.get_passage(
                ref.paper_id, ref.chunk_id
            )
        path = self.folder / "tracker.md"
        path.write_text(render_markdown(view, found), encoding="utf-8")
        self.exports += 1
        return path

    def snapshot(self):
        tracker = self.get_tracker()
        return (
            [paper.paper_id for paper in self.list_papers(1)],
            [(s.section_id, s.name, s.summary) for s in self.list_sections(1)],
            tracker.overview,
        )


class ScriptedClient(FakeModelClient):
    """a fake client whose embeddings can fail the first few times."""

    def __init__(self, script, fail_embeds=0):
        super().__init__(script)
        self.fail_embeds = fail_embeds

    def embed(self, texts):
        if self.fail_embeds > 0:
            self.fail_embeds -= 1
            raise ModelError("the embedding service is down")
        return super().embed(texts)


def text(value):
    if not isinstance(value, str):
        value = json.dumps(value)
    return ModelReply(content=value)


def cite(paper_id, chunk_id="p2-c1"):
    return {"paper_id": paper_id, "chunk_id": chunk_id}


def label(kind, **changes):
    value = {
        "kind": kind,
        "section_id": None,
        "new_section_name": None,
        "redundant_with_paper_id": None,
        "relationship": None,
        "related_section_ids": [],
        "reason": "The paper reviews notes weekly, as the saved paper does.",
        "citations": [cite("NEW")],
    }
    if kind == "new_angle":
        value.update(new_section_name="Lab memory studies")
    if kind == "adds_to":
        value.update(
            section_id=1, relationship="agrees", citations=[cite("NEW"), cite(1)]
        )
    if kind == "redundant":
        value.update(
            section_id=1,
            redundant_with_paper_id=1,
            citations=[cite("NEW"), cite(1)],
        )
    value.update(changes)
    return value


def card_replies(title="Learning With Notes"):
    chunks = chunk_pages(PAGES, settings())
    notes = {
        "batch_code": batch_code(chunks),
        "findings": [
            {"text": "Weekly review raised exam scores.", "chunk_ids": ["p2-c1"]}
        ],
        "method_note": "A survey of students.",
        "limitation_note": "One university only.",
        "quote_candidates": [],
    }
    metadata = {"title": title, "authors": ["Ada Smith"], "year": 2021}
    return {
        "card_metadata": [text(metadata)],
        "card_notes": [text(notes)],
        "card_synthesis": [text(good_synthesis())],
    }


def lookup():
    call = ToolCall(id="lookup-1", name="list_sections", arguments="{}")
    return ModelReply(tool_calls=[call])


def script(kind, title="Learning With Notes", first=False, **changes):
    """replies for one whole paper. first=True means the tracker has no sections."""
    steps = card_replies(title)
    comparing = [text(label(kind, **changes))]
    if not first:
        comparing.insert(0, lookup())
    steps["comparing"] = comparing
    if kind in ("new_angle", "adds_to"):
        steps["section_summary"] = [text(SUMMARY)]
        steps["overview"] = [text(OVERVIEW)]
    return steps


def extracted(name="a.pdf"):
    return ExtractedPdf(
        sha256=hashlib.sha256(name.encode()).hexdigest(),
        original_filename=name,
        data=b"%PDF-synthetic",
        pages=PAGES,
    )


def new_store(folder):
    store = RecordingStore(folder)
    store.create_tracker(QUESTION)
    return store


def step_names(client):
    names = []
    for call in client.calls:
        if call["step"] != "embedding":
            names.append(call["step"])
    return names


FOUR_KINDS = ("new_angle", "adds_to", "redundant", "not_relevant")


def fill_store(store, kinds=FOUR_KINDS):
    """run one paper per kind through the real processor and return the records."""
    from research_tracker.processor import Processor

    records = []
    for number, kind in enumerate(kinds, start=1):
        name = f"paper{number}.pdf"
        first = number == 1
        steps = script(kind, title=f"Paper Title {number}", first=first)
        processor = Processor(store, FakeModelClient(steps), settings())
        records.append(processor.process(1, extracted(name)))
    return records


def combined_script(kinds=FOUR_KINDS, skip=()):
    """one script for several papers in order. a paper in skip gets three bad cards."""
    merged = {}
    for number, kind in enumerate(kinds, start=1):
        if number in skip:
            steps = {"card_metadata": [ModelReply(content="not json")] * 3}
        else:
            steps = script(kind, title=f"Paper Title {number}", first=number == 1)
        for step, replies in steps.items():
            merged.setdefault(step, []).extend(replies)
    return merged
