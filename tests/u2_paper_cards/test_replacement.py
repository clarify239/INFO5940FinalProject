from research_tracker.errors import ModelError
from research_tracker.model_client.base import ModelReply
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.models import RawQuote
from research_tracker.quotes import check_with_replacement
from tests.u2_paper_cards.conftest import PAGE_TWO

GOOD = "Students who reviewed their notes weekly scored higher on the final exam"
WRONG = "Students who reviewed their notes daily scored higher on the final exam"
CONTEXT = "PDF page 2:\n" + PAGE_TWO


def run(quote, client, paper_pages, settings, context=CONTEXT):
    return check_with_replacement(quote, paper_pages, context, client, settings)


def test_verified_quote_makes_no_call(paper_pages, settings):
    client = FakeModelClient()
    result = run(RawQuote(text=GOOD, pdf_page=2), client, paper_pages, settings)
    assert result.status == "verified" and result.replaced is False
    assert client.calls == ()


def test_replacement_that_passes(paper_pages, settings, reply):
    client = FakeModelClient(
        {"quote_replacement": [reply({"text": GOOD, "pdf_page": 2})]}
    )
    result = run(RawQuote(text=WRONG, pdf_page=2), client, paper_pages, settings)
    assert result.status == "verified" and result.replaced is True
    assert result.text == GOOD
    assert len(client.calls) == 1


def test_replacement_that_also_fails_is_saved(paper_pages, settings, reply):
    other = "This replacement quote does not appear anywhere in the paper"
    client = FakeModelClient(
        {"quote_replacement": [reply({"text": other, "pdf_page": 2})]}
    )
    result = run(RawQuote(text=WRONG, pdf_page=2), client, paper_pages, settings)
    assert result.status == "not_found" and result.replaced is True
    assert result.text == other
    assert len(client.calls) == 1


def test_short_replacement_is_too_short(paper_pages, settings, reply):
    client = FakeModelClient(
        {"quote_replacement": [reply({"text": "scored higher", "pdf_page": 2})]}
    )
    result = run(RawQuote(text=WRONG, pdf_page=2), client, paper_pages, settings)
    assert result.status == "too_short" and result.replaced is True


def test_failed_request_keeps_original(paper_pages, settings):
    client = FakeModelClient({"quote_replacement": [ModelError("timeout")]})
    result = run(RawQuote(text=WRONG, pdf_page=2), client, paper_pages, settings)
    assert result.text == WRONG
    assert result.status == "not_found" and result.replaced is False


def test_invalid_reply_keeps_original(paper_pages, settings):
    client = FakeModelClient({"quote_replacement": [ModelReply(content="not json")]})
    result = run(RawQuote(text="too short", pdf_page=2), client, paper_pages, settings)
    assert result.text == "too short"
    assert result.status == "too_short" and result.replaced is False


def test_empty_context_makes_no_call(paper_pages, settings):
    client = FakeModelClient()
    result = run(
        RawQuote(text=WRONG, pdf_page=9), client, paper_pages, settings, context=""
    )
    assert result.status == "not_found" and result.replaced is False
    assert client.calls == ()


def test_prompt_gives_reason_and_marked_context(paper_pages, settings, reply):
    client = FakeModelClient(
        {"quote_replacement": [reply({"text": GOOD, "pdf_page": 2})]}
    )
    run(RawQuote(text="too short", pdf_page=2), client, paper_pages, settings)
    system, user = client.calls[0]["messages"]
    assert PAGE_TWO not in system["content"]
    assert "fewer than 8 words" in user["content"]
    assert "<<<SOURCE>>>\nPDF page 2:\n" + PAGE_TWO in user["content"]
    assert client.calls[0]["schema"]["title"] == "RawQuote"
