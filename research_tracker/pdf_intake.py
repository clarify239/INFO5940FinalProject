from hashlib import sha256
from io import BytesIO

from pypdf import PdfReader

from research_tracker.models import ExtractedPdf
from research_tracker.settings import Settings
from research_tracker.storage.contracts import TrackerStore


class PdfRejected(ValueError):
    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.message = message
        self.status = status


def sha256_of(data: bytes) -> str:
    return sha256(data).hexdigest()


def extract_pages(data: bytes, settings: Settings) -> list[str]:
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise PdfRejected("Encrypted PDFs are not supported.")
        count = len(reader.pages)
        if count == 0:
            raise PdfRejected("This PDF has no pages.")
        if count > settings.max_pdf_pages:
            raise PdfRejected(
                f"Upload a PDF with at most {settings.max_pdf_pages} pages."
            )
        pages = []
        for page in reader.pages:
            pages.append(page.extract_text() or "")
    except PdfRejected:
        raise
    except Exception:
        raise PdfRejected(
            "This PDF could not be read. Try a different text-based PDF."
        ) from None
    characters = 0
    for text in pages:
        for character in text:
            if not character.isspace():
                characters += 1
    if characters < settings.min_text_chars:
        raise PdfRejected(
            "This PDF has too little extractable text. Scanned PDFs are not supported."
        )
    return pages


def check_upload(
    data: bytes,
    original_filename: str,
    store: TrackerStore,
    tracker_id: int,
    settings: Settings,
) -> ExtractedPdf:
    if store.get_tracker_by_id(tracker_id) is None:
        raise PdfRejected("This tracker does not exist.", 404)
    if len(data) > settings.max_upload_bytes:
        raise PdfRejected("Upload a PDF no larger than 25 MiB.", 413)
    if not data.startswith(b"%PDF-"):
        raise PdfRejected("Upload a PDF file.", 400)
    if store.paper_count(tracker_id) >= settings.max_papers:
        raise PdfRejected(
            f"This tracker already holds {settings.max_papers} papers.", 409
        )
    digest = sha256_of(data)
    if store.paper_exists(tracker_id, digest):
        raise PdfRejected("This PDF is already in the tracker", 409)
    pages = extract_pages(data, settings)
    return ExtractedPdf(
        sha256=digest, original_filename=original_filename, data=data, pages=pages
    )
