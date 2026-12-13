import pytest

from research_tracker.pdf_intake import (
    check_upload,
    extract_pages,
    PdfRejected,
    sha256_of,
)


def test_extract_keeps_blank_pages(pdf_factory, config):
    data = pdf_factory(["Evidence " * 30, None, "Limitations " * 30])
    pages = extract_pages(data, config)
    assert len(pages) == 3
    assert "Evidence" in pages[0] and pages[1] == "" and "Limitations" in pages[2]


def test_valid_upload_is_read_only(pdf_factory, config, tracker):
    data = pdf_factory()
    result = check_upload(data, "paper.pdf", tracker, 1, config)
    assert result.sha256 == sha256_of(data)
    assert result.data == data and "research" in result.pages[0]
    assert tracker.paper_count(1) == 0 and tracker.list_sections(1) == []


@pytest.mark.parametrize("data", [b"not a PDF", b"%PDF-broken"])
def test_invalid_pdf(data, config, tracker):
    with pytest.raises(PdfRejected):
        check_upload(data, "paper.pdf", tracker, 1, config)
    assert tracker.paper_count(1) == 0


@pytest.mark.parametrize("password", ["secret", ""])
def test_encrypted_pdf(pdf_factory, config, password):
    with pytest.raises(PdfRejected, match="Encrypted"):
        extract_pages(pdf_factory(password=password), config)


@pytest.mark.parametrize("count", [0, 21])
def test_page_limits(pdf_factory, config, count):
    with pytest.raises(PdfRejected, match="pages"):
        extract_pages(pdf_factory(["Evidence " * 30] * count), config)


def test_twenty_pages_allowed(pdf_factory, config):
    assert len(extract_pages(pdf_factory(["Evidence " * 30] * 20), config)) == 20


@pytest.mark.parametrize("text", [None, "", "Short title", " " * 120])
def test_low_text(pdf_factory, config, text):
    with pytest.raises(PdfRejected, match="too little"):
        extract_pages(pdf_factory([text]), config)


def test_text_threshold(pdf_factory, config):
    assert extract_pages(pdf_factory(["a" * 100]), config)
    with pytest.raises(PdfRejected):
        extract_pages(pdf_factory(["a" * 99]), config)


def test_missing_tracker(pdf_factory, config, tracker):
    with pytest.raises(PdfRejected) as error:
        check_upload(pdf_factory(), "paper.pdf", tracker, 2, config)
    assert error.value.status == 404


def test_size_boundary(monkeypatch, config, tracker):
    monkeypatch.setattr(
        "research_tracker.pdf_intake.extract_pages", lambda data, settings: ["Evidence"]
    )
    data = b"%PDF-" + b" " * (config.max_upload_bytes - 5)
    assert check_upload(data, "paper.pdf", tracker, 1, config).sha256 == sha256_of(data)
    with pytest.raises(PdfRejected) as error:
        check_upload(data + b"x", "paper.pdf", tracker, 1, config)
    assert error.value.status == 413


def test_duplicate_before_extraction(
    monkeypatch, pdf_factory, config, tracker, draft_factory
):
    data = pdf_factory()
    draft = draft_factory()
    draft.extracted.sha256 = sha256_of(data)
    tracker.commit(1, draft)

    def unexpected(data, settings):
        raise AssertionError("duplicate reached extraction")

    monkeypatch.setattr("research_tracker.pdf_intake.extract_pages", unexpected)
    with pytest.raises(PdfRejected, match="already in the tracker"):
        check_upload(data, "copy.pdf", tracker, 1, config)
    assert tracker.paper_count(1) == 1


def test_full_tracker(pdf_factory, config, tracker, draft_factory):
    for number in range(10):
        tracker.commit(1, draft_factory(str(number), kind="not_relevant"))
    with pytest.raises(PdfRejected, match="10 papers"):
        check_upload(pdf_factory(), "paper.pdf", tracker, 1, config)
    assert tracker.paper_count(1) == 10


def test_uncommitted_upload_can_retry(pdf_factory, config, tracker):
    data = pdf_factory()
    first = check_upload(data, "paper.pdf", tracker, 1, config)
    second = check_upload(data, "paper.pdf", tracker, 1, config)
    assert first.sha256 == second.sha256 and tracker.paper_count(1) == 0
