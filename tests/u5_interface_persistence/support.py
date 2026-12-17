"""shared u5 test helpers: drafts, a store in a temporary folder, fake indexes."""

import hashlib
import json
from io import BytesIO
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from research_tracker.models import (
    Card,
    Chunk,
    Classification,
    ExtractedPdf,
    Finding,
    PaperDraft,
    Passage,
    PassageRef,
    Quote,
    TrackerUpdate,
)
from research_tracker.settings import load_settings
from tests.fakes.fake_store import _cosine
from tests.u2_paper_cards.conftest import PAGE_ONE, PAGE_THREE, PAGE_TWO

PAGES = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "pages.json").read_text(encoding="utf-8")
)


def make_draft(
    pages=None,
    name="one",
    kind="new_angle",
    section_id=None,
    target=None,
    embedding=(1.0, 0.0),
):
    """the same synthetic draft the shared conftest builds, usable outside fixtures."""
    pages = list(pages or PAGES)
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
        chunk_embeddings=[list(embedding)],
        card_embedding=list(embedding),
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


def store_settings(folder, **overrides):
    return load_settings({"data_dir": folder, **overrides}, env_file=None)


class MemoryIndex:
    """an in-memory stand-in for u1's PassageIndex with switches to make it fail."""

    def __init__(self):
        self.papers = {}
        self.fail_add_after_passages = False
        self.fail_delete = False
        self.deleted = []

    def add_paper(
        self, paper_id, chunks, embeddings, card_embedding, *, display_name=None
    ):
        if paper_id in self.papers:
            raise ValueError("This paper already has index entries.")
        self.papers[paper_id] = {
            "chunks": list(chunks),
            "embeddings": [list(vector) for vector in embeddings],
            "card": None,
            "name": display_name or f"Paper {paper_id}",
        }
        if self.fail_add_after_passages:
            raise RuntimeError("injected index failure after the passages")
        self.papers[paper_id]["card"] = list(card_embedding)

    def delete_paper(self, paper_id):
        if self.fail_delete:
            raise RuntimeError("injected index delete failure")
        self.deleted.append(paper_id)
        self.papers.pop(paper_id, None)

    def search(self, embedding, allowed, k):
        ranked = []
        for paper_id in allowed:
            entry = self.papers.get(paper_id)
            if entry is None:
                continue
            for chunk, vector in zip(entry["chunks"], entry["embeddings"]):
                ranked.append((-_cosine(embedding, vector), paper_id, chunk.chunk_id))
        ranked.sort()
        return [self.get_passage(p, c) for _, p, c in ranked[: min(k, 10)]]

    def similar_paper_ids(self, embedding, allowed, k):
        ranked = []
        for paper_id in allowed:
            entry = self.papers.get(paper_id)
            if entry is not None and entry["card"] is not None:
                ranked.append((-_cosine(embedding, entry["card"]), paper_id))
        ranked.sort()
        return [paper_id for _, paper_id in ranked[: min(k, 10)]]

    def get_passage(self, paper_id, chunk_id):
        entry = self.papers.get(paper_id)
        if entry is None:
            return None
        for chunk in entry["chunks"]:
            if chunk.chunk_id == chunk_id:
                return Passage(
                    paper_id=paper_id,
                    chunk_id=chunk_id,
                    pdf_page=chunk.pdf_page,
                    display_name=entry["name"],
                    text=chunk.text,
                )
        return None


def make_pdf(title: str) -> bytes:
    """a three-page text PDF that passes check_upload, titled for the fake model."""
    writer = PdfWriter()
    pages = [PAGE_ONE.replace("Learning With Notes", title), PAGE_TWO, PAGE_THREE]
    for text in pages:
        page = writer.add_blank_page(width=612, height=792)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {
                NameObject("/Font"): DictionaryObject(
                    {NameObject("/F1"): writer._add_object(font)}
                )
            }
        )
        safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 50 700 Td ({safe}) Tj ET".encode("ascii"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()
