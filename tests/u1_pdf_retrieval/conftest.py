from io import BytesIO

import pytest
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject

from research_tracker.settings import load_settings
from tests.fakes.fake_store import FakeTrackerStore


@pytest.fixture
def config():
    return load_settings(env_file=None)


@pytest.fixture
def pdf_factory():
    def make_pdf(texts=None, password=None):
        writer = PdfWriter()
        if texts is None:
            texts = ["Synthetic research evidence " * 12]
        for text in texts:
            page = writer.add_blank_page(width=612, height=792)
            if text is None:
                continue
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
        if password is not None:
            writer.encrypt(password, algorithm="RC4-128")
        output = BytesIO()
        writer.write(output)
        return output.getvalue()

    return make_pdf


@pytest.fixture
def tracker():
    store = FakeTrackerStore()
    store.create_tracker("Synthetic research question")
    return store
