import hashlib
import json
import pytest
from research_tracker.indexer import InMemoryPassages
from research_tracker.models import (
    Card,
    Chunk,
    Classification,
    ExtractedPdf,
    Finding,
    PaperDraft,
    PassageRef,
    Quote,
    TrackerUpdate,
)
from research_tracker.model_client.base import ModelReply, ToolCall
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.settings import load_settings
from tests.fakes.fake_store import FakeTrackerStore

QUESTION = "How does the timing of note review affect exam performance?"

NEW_PAGES = [
    (
        "Students who reviewed lecture notes within a day scored higher on exams "
        "than students who waited a week before reviewing."
    ),
    (
        "We ran a field experiment with three hundred first-year psychology "
        "students at two universities over one term."
    ),
]

SAVED = {
    "Spacing Notes": [
        (
            "Weekly review of notes raised final exam scores compared with a single "
            "review before the exam."
        ),
        "The survey covered two hundred students in four courses.",
    ],
    "Review Timing Again": [
        "Reviewing notes soon after class improved recall on later quizzes.",
        "A lab study with sixty volunteers measured recall after one week.",
    ],
    "Attending Lectures": [
        "Students who attended more lectures took more complete notes.",
        "Attendance records from one large course were analyzed.",
    ],
    "Garden Soil": [
        "Compost improved tomato yields in small garden plots.",
        "Plots were measured over two growing seasons.",
    ],
}


def page_chunks(pages: list[str]) -> list[Chunk]:
    chunks = []
    for number, page in enumerate(pages, start=1):
        chunks.append(
            Chunk(
                chunk_id=f"p{number}-c1",
                pdf_page=number,
                text=page,
                start_offset=0,
                end_offset=len(page),
            )
        )
    return chunks


def make_card(
    title: str,
    references: list[PassageRef],
    methods: str = "A survey of students.",
    findings: bool = True,
) -> Card:
    found = []
    reason = None
    if findings:
        found = [Finding(text=f"{title} reports a finding.", passages=references)]
    else:
        reason = "Nothing in the paper addresses the research question."
    return Card(
        title=title,
        authors=["Ada Smith"],
        year=2021,
        methods=methods,
        limitations="Not stated in the paper",
        findings=found,
        no_findings_reason=reason,
        quotes=[Quote(text="a quoted sentence", pdf_page=1, status="not_found")],
    )


def make_draft(title, label, update, card_embedding, client):
    pages = SAVED[title]
    chunks = page_chunks(pages)
    reference = PassageRef(paper_id="NEW", chunk_id="p1-c1", pdf_page=1)
    return PaperDraft(
        extracted=ExtractedPdf(
            sha256=hashlib.sha256(title.encode()).hexdigest(),
            original_filename=title + ".pdf",
            data=b"%PDF-synthetic",
            pages=pages,
        ),
        chunks=chunks,
        chunk_embeddings=client.embed([chunk.text for chunk in chunks]),
        card_embedding=card_embedding,
        card=make_card(title, [reference]),
        classification=Classification(**label),
        tracker_update=TrackerUpdate(**update),
    )


def new_angle(name):
    reference = PassageRef(paper_id="NEW", chunk_id="p1-c1", pdf_page=1)
    label = {
        "kind": "new_angle",
        "new_section_name": name,
        "reason": "It starts a section.",
        "citations": [reference],
    }
    update = {"new_section": name, "overview": "Overview."}
    return label, update


def addition(section_id, target):
    label = {
        "kind": "adds_to",
        "section_id": section_id,
        "relationship": "agrees",
        "reason": "It adds evidence.",
        "citations": [
            PassageRef(paper_id="NEW", chunk_id="p1-c1", pdf_page=1),
            PassageRef(paper_id=target, chunk_id="p1-c1", pdf_page=1),
        ],
    }
    update = {"updated_section_id": section_id, "overview": "Overview."}
    return label, update


def unrelated():
    label = {
        "kind": "not_relevant",
        "reason": "It is about gardens.",
        "citations": [PassageRef(paper_id="NEW", chunk_id="p1-c1", pdf_page=1)],
    }
    return label, {"overview": "Overview."}


def build_store(client, with_sections=True):
    store = FakeTrackerStore()
    store.create_tracker(QUESTION)
    if not with_sections:
        label, update = unrelated()
        draft = make_draft("Garden Soil", label, update, [0, 0, 0, 1], client)
        store.commit(1, draft)
        return store
    # paper 1 starts section 1, paper 2 adds to it, paper 3 starts section 2.
    label, update = new_angle("Note review timing")
    store.commit(1, make_draft("Spacing Notes", label, update, [1, 0, 0, 0], client))
    label, update = addition(1, 1)
    draft = make_draft("Review Timing Again", label, update, [0.9, 0.1, 0, 0], client)
    store.commit(1, draft)
    label, update = new_angle("Lecture attendance")
    draft = make_draft("Attending Lectures", label, update, [0, 1, 0, 0], client)
    store.commit(1, draft)
    label, update = unrelated()
    store.commit(1, make_draft("Garden Soil", label, update, [0.95, 0, 0, 0], client))
    return store


@pytest.fixture
def settings():
    return load_settings(env_file=None)


@pytest.fixture
def embedder():
    return FakeModelClient()


@pytest.fixture
def store(embedder):
    return build_store(embedder)


@pytest.fixture
def empty_store():
    store = FakeTrackerStore()
    store.create_tracker(QUESTION)
    return store


@pytest.fixture
def unrelated_store(embedder):
    return build_store(embedder, with_sections=False)


@pytest.fixture
def new_chunks():
    return page_chunks(NEW_PAGES)


@pytest.fixture
def new_passages(new_chunks, embedder):
    vectors = embedder.embed([chunk.text for chunk in new_chunks])
    return InMemoryPassages(new_chunks, vectors, display_name="New paper")


@pytest.fixture
def new_card():
    references = [
        PassageRef(paper_id="NEW", chunk_id="p1-c1", pdf_page=1),
        PassageRef(paper_id="NEW", chunk_id="p2-c1", pdf_page=2),
    ]
    return make_card(
        "Review Soon",
        references,
        methods="A field experiment with three hundred first-year students at two "
        "universities over one term.",
    )


@pytest.fixture
def empty_card():
    return make_card("Review Soon", [], findings=False)


def text(value) -> ModelReply:
    if not isinstance(value, str):
        value = json.dumps(value)
    return ModelReply(content=value)


def tool(name, arguments, call_id="call-1") -> ModelReply:
    if not isinstance(arguments, str):
        arguments = json.dumps(arguments)
    return ModelReply(tool_calls=[ToolCall(id=call_id, name=name, arguments=arguments)])


def lookup() -> ModelReply:
    # the loop accepts a label only after one lookup has run.
    return tool("list_sections", {}, call_id="lookup-1")


def tools_reply(*calls) -> ModelReply:
    items = []
    for number, (name, arguments) in enumerate(calls, start=1):
        items.append(
            ToolCall(id=f"call-{number}", name=name, arguments=json.dumps(arguments))
        )
    return ModelReply(tool_calls=items)


def cite(paper_id, chunk_id="p1-c1"):
    return {"paper_id": paper_id, "chunk_id": chunk_id}


def label(kind="adds_to", **changes):
    value = {
        "kind": kind,
        "section_id": None,
        "new_section_name": None,
        "redundant_with_paper_id": None,
        "relationship": None,
        "related_section_ids": [],
        "reason": "The new paper agrees with the saved paper on review timing.",
        "citations": [cite("NEW"), cite(1)],
    }
    if kind == "adds_to":
        value.update(section_id=1, relationship="agrees")
    if kind == "new_angle":
        value.update(new_section_name="Lab memory studies", citations=[cite("NEW")])
    if kind == "not_relevant":
        value.update(citations=[cite("NEW")])
    if kind == "redundant":
        value.update(redundant_with_paper_id=1, section_id=1)
    value.update(changes)
    return value


def client_with(replies) -> FakeModelClient:
    return FakeModelClient({"comparing": list(replies)})


def chat_calls(client) -> list[dict]:
    calls = []
    for call in client.calls:
        if call["step"] == "comparing":
            calls.append(call)
    return calls
