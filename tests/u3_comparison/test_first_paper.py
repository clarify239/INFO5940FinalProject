import pytest
from research_tracker.agent.comparison import classify
from research_tracker.errors import ComparisonFailed, ModelError, StepFailed
from tests.u3_comparison.conftest import (
    QUESTION,
    chat_calls,
    cite,
    client_with,
    label,
    lookup,
    text,
    tool,
)

CARD_EMBEDDING = [1.0, 0.0, 0.0, 0.0]


def run(card, passages, store, client, settings):
    return classify(card, passages, CARD_EMBEDDING, QUESTION, store, client, settings)


def test_empty_tracker_uses_one_tool_free_call(
    new_card, new_passages, empty_store, settings
):
    client = client_with([text(label("new_angle"))])
    result = run(new_card, new_passages, empty_store, client, settings)
    assert result.kind == "new_angle"
    assert result.new_section_name == "Lab memory studies"
    calls = chat_calls(client)
    assert len(calls) == 1
    assert calls[0]["tools"] == [] and calls[0]["schema"] is not None


def test_only_not_relevant_papers_uses_first_call(
    new_card, new_passages, unrelated_store, settings
):
    client = client_with([text(label("not_relevant"))])
    result = run(new_card, new_passages, unrelated_store, client, settings)
    assert result.kind == "not_relevant"
    assert len(chat_calls(client)) == 1


def test_one_section_uses_the_loop(new_card, new_passages, store, settings):
    client = client_with([lookup(), text(label())])
    result = run(new_card, new_passages, store, client, settings)
    assert result.kind == "adds_to"
    assert chat_calls(client)[0]["tools"] != []


def test_first_call_rejects_other_labels(new_card, new_passages, empty_store, settings):
    replies = [text(label()), text(label("redundant")), text(label("new_angle"))]
    client = client_with(replies)
    result = run(new_card, new_passages, empty_store, client, settings)
    assert result.kind == "new_angle"
    assert len(chat_calls(client)) == 3


def test_first_call_rejects_saved_paper_citation(
    new_card, new_passages, unrelated_store, settings
):
    bad = label("not_relevant", citations=[cite("NEW"), cite(1)])
    client = client_with([text(bad), text(bad), text(bad)])
    with pytest.raises(ComparisonFailed):
        run(new_card, new_passages, unrelated_store, client, settings)


def test_three_failures_raise(new_card, new_passages, empty_store, settings):
    client = client_with([ModelError("down"), text("nonsense"), text("{}")])
    with pytest.raises(ComparisonFailed) as error:
        run(new_card, new_passages, empty_store, client, settings)
    assert isinstance(error.value, StepFailed)
    assert len(chat_calls(client)) == 3
    assert "could not be compared" in str(error.value)


def test_same_messages_on_each_attempt(new_card, new_passages, empty_store, settings):
    client = client_with([text("bad"), text("bad"), text(label("new_angle"))])
    run(new_card, new_passages, empty_store, client, settings)
    calls = chat_calls(client)
    assert calls[0]["messages"] == calls[1]["messages"] == calls[2]["messages"]


def test_no_findings_card_cites_a_question_passage(
    empty_card, new_passages, empty_store, settings
):
    value = label("not_relevant", citations=[cite("NEW", "p2-c1")])
    client = client_with([text(value)])
    result = run(empty_card, new_passages, empty_store, client, settings)
    assert result.citations[0].pdf_page == 2
    prompt = chat_calls(client)[0]["messages"][1]["content"]
    assert "closest to the research question" in prompt


def test_first_call_never_offers_tools(new_card, new_passages, empty_store, settings):
    client = client_with([tool("list_sections", {}), text(label("new_angle"))])
    result = run(new_card, new_passages, empty_store, client, settings)
    assert result.kind == "new_angle"
    assert all(call["tools"] == [] for call in chat_calls(client))
