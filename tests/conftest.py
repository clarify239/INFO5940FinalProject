import hashlib
import json
from pathlib import Path
import pytest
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
from research_tracker.model_client.fake import FakeModelClient
from tests.fakes.fake_store import FakeTrackerStore


@pytest.fixture
def pages():
    return json.loads((Path(__file__).parent / "fixtures" / "pages.json").read_text())


@pytest.fixture
def fake_client():
    return FakeModelClient()


@pytest.fixture
def store_factory():
    return FakeTrackerStore


@pytest.fixture
def draft_factory(pages):
    def build(name="one", kind="new_angle", section_id=None, target=None):
        reference = PassageRef(paper_id="NEW", chunk_id="p1-c1", pdf_page=1)
        label = {
            "kind": kind,
            "reason": "Synthetic test evidence.",
            "citations": [reference],
        }
        update = {"overview": "Synthetic updated overview", "citations": [reference]}
        if kind == "new_angle":
            label["new_section_name"] = "Synthetic angle " + name
            update["new_section"] = label["new_section_name"]
        elif kind in {"adds_to", "redundant"}:
            label["section_id"] = section_id
            update["updated_section_id"] = section_id
            if kind == "adds_to":
                label["relationship"] = "extends"
            else:
                label["redundant_with_paper_id"] = target
            label["citations"].append(
                PassageRef(paper_id=target or 1, chunk_id="p1-c1", pdf_page=1)
            )
        return PaperDraft(
            extracted=ExtractedPdf(
                sha256=hashlib.sha256(name.encode()).hexdigest(),
                original_filename=name + ".pdf",
                data=b"%PDF-synthetic-" + name.encode(),
                pages=pages,
            ),
            chunks=[
                Chunk(
                    chunk_id="p1-c1",
                    pdf_page=1,
                    text=pages[0],
                    start_offset=0,
                    end_offset=len(pages[0]),
                )
            ],
            chunk_embeddings=[[1.0, 0.0]],
            card_embedding=[1.0, 0.0],
            card=Card(
                title=name,
                authors=None,
                year=2021,
                methods="Synthetic method",
                limitations="Not stated in the paper",
                findings=[Finding(text="Synthetic finding", passages=[reference])],
                quotes=[Quote(text=pages[0], pdf_page=1, status="verified")],
            ),
            classification=Classification(**label),
            tracker_update=TrackerUpdate(**update),
        )

    return build
