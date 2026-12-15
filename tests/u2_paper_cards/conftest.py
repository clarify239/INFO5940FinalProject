import json
import pytest
from research_tracker.cards import batch_code
from research_tracker.indexer import chunk_pages
from research_tracker.model_client.base import ModelReply
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.settings import load_settings

PAGE_ONE = (
    "Learning With Notes\n"
    "Ada Smith and Ben Jones\n"
    "Published 2021\n"
    "This study examines how university students take notes during lectures "
    "and how they review those notes before an exam."
)
PAGE_TWO = (
    "We surveyed two hundred students across four courses during one semester. "
    "Students who reviewed their notes weekly scored higher on the final exam "
    "than students who reviewed them only once."
)
PAGE_THREE = (
    "The sample came from a single university, so the results may not apply "
    "to other settings. Future work should test longer review schedules."
)


@pytest.fixture
def settings():
    return load_settings(env_file=None)


@pytest.fixture
def paper_pages():
    return [PAGE_ONE, PAGE_TWO, PAGE_THREE]


@pytest.fixture
def paper_chunks(paper_pages, settings):
    return chunk_pages(paper_pages, settings)


@pytest.fixture
def reply():
    def build(value):
        return ModelReply(content=json.dumps(value))

    return build


@pytest.fixture
def card_script(reply, paper_chunks):
    def build(synthesis=None, notes=None, metadata=None, replacements=(), chunks=None):
        code = batch_code(chunks or paper_chunks)
        if metadata is None:
            metadata = {
                "title": "Learning With Notes",
                "authors": ["Ada Smith", "Ben Jones"],
                "year": 2021,
            }
        if notes is None:
            notes = [
                {
                    "batch_code": code,
                    "findings": [
                        {
                            "text": "Weekly review raised exam scores.",
                            "chunk_ids": ["p2-c1"],
                        }
                    ],
                    "method_note": "A survey of students.",
                    "limitation_note": "One university only.",
                    "quote_candidates": [],
                }
            ]
        if synthesis is None:
            synthesis = good_synthesis()
        scripts = {
            "card_metadata": [reply(metadata)],
            "card_notes": [reply(item) for item in notes],
            "card_synthesis": [reply(synthesis)],
            "quote_replacement": list(replacements),
        }
        return FakeModelClient(scripts)

    return build


def good_synthesis(**changes):
    value = {
        "findings": [
            {"text": "Weekly review raised exam scores.", "chunk_ids": ["p2-c1"]}
        ],
        "methods": "A survey of two hundred students.",
        "limitations": "One university only.",
        "quotes": [
            {
                "text": "Students who reviewed their notes weekly scored higher "
                "on the final exam",
                "pdf_page": 2,
            }
        ],
        "no_findings_reason": None,
    }
    value.update(changes)
    return value


def steps(client):
    names = []
    for call in client.calls:
        names.append(call["step"])
    return names
