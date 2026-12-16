import pytest
from research_tracker.agent import comparison
from research_tracker.agent.comparison import Evidence, classify, final_call
from research_tracker.agent.prompts import final_messages
from research_tracker.agent.tools import ToolBox
from research_tracker.errors import ComparisonFailed, ModelError, StepFailed
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.models import Passage
from research_tracker.settings import load_settings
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


def passage(paper_id, chunk_id, words):
    return Passage(
        paper_id=paper_id,
        chunk_id=chunk_id,
        pdf_page=2,
        display_name=f"Paper {paper_id}",
        text=("evidence " * words).strip(),
    )


def evidence_for(store, retrieved, seeds=None):
    tools = ToolBox(store, None, FakeModelClient(), load_settings(env_file=None), 1)
    if seeds is None:
        seeds = store.similar_cards(CARD_EMBEDDING, {1, 2, 3}, 3)
    return Evidence(
        seeds=seeds,
        question_passages=[],
        retrieved=retrieved,
        context=tools.context,
        store=store,
    )


def test_not_run_when_the_loop_labels(new_card, new_passages, store, settings):
    client = client_with([lookup(), text(label())])
    run(new_card, new_passages, store, client, settings)
    assert all(call["schema"] is None for call in chat_calls(client))


def test_worst_case_is_cap_plus_three(new_card, new_passages, store, settings):
    client = client_with([tool("list_sections", {})] * 6 + [text("bad")] * 3)
    with pytest.raises(ComparisonFailed):
        run(new_card, new_passages, store, client, settings)
    assert len(chat_calls(client)) == settings.comparison_max_attempts == 9


def test_final_retries_reuse_the_same_messages(new_card, new_passages, store, settings):
    replies = [text("bad")] * 3 + [ModelError("down"), text("bad"), text(label())]
    client = client_with(replies)
    assert run(new_card, new_passages, store, client, settings).kind == "adds_to"
    finals = [call for call in chat_calls(client) if call["schema"] is not None]
    assert len(finals) == 3
    assert finals[0]["messages"] == finals[1]["messages"] == finals[2]["messages"]
    assert all(call["tools"] == [] for call in finals)


def test_retrieved_passages_most_recent_first(new_card, store, settings):
    retrieved = [passage(1, "p2-c1", 5), passage(3, "p2-c1", 5)]
    client = client_with([text(label())])
    final_call(new_card, evidence_for(store, retrieved), QUESTION, client, settings)
    prompt = chat_calls(client)[0]["messages"][1]["content"]
    assert prompt.index("[3/p2-c1 p.2]") < prompt.index("[1/p2-c1 p.2]")


def test_retrieved_passages_cut_to_the_budget(new_card, store):
    retrieved = []
    for number in range(1, 4):
        retrieved.append(passage(number, "p2-c1", 120))
    base = load_settings(env_file=None)
    plain = evidence_for(store, [])
    views = comparison.seed_views(plain.seeds, plain.context.sections)
    sections = list(plain.context.sections.values())
    messages = final_messages(QUESTION, new_card, sections, views, [], [])
    used = comparison.tokens(messages, base, schema=comparison.LabelOutput)
    small = load_settings({"context_length": used + 500 + 2048 + 512}, env_file=None)
    client = client_with([text(label())])
    final_call(new_card, evidence_for(store, retrieved), QUESTION, client, small)
    prompt = chat_calls(client)[0]["messages"][1]["content"]
    assert "[3/p2-c1 p.2]" in prompt
    assert "[1/p2-c1 p.2]" not in prompt


def test_only_shown_passages_and_finding_references_are_citable(
    new_card, store, settings
):
    shown = passage(3, "p2-c1", 5)
    ok = label(section_id=2, citations=[cite("NEW"), cite(3, "p2-c1")])
    client = client_with([text(ok)])
    result = final_call(
        new_card, evidence_for(store, [shown]), QUESTION, client, settings
    )
    assert result.section_id == 2
    hidden = label(citations=[cite("NEW"), cite(1, "p2-c1")])
    client = client_with([text(hidden)] * 3)
    with pytest.raises(ComparisonFailed):
        final_call(new_card, evidence_for(store, [shown]), QUESTION, client, settings)
    seed_finding = label(citations=[cite("NEW", "p2-c1"), cite(2)])
    client = client_with([text(seed_finding)])
    assert final_call(new_card, evidence_for(store, []), QUESTION, client, settings)


def test_duplicate_retrieved_passages_shown_once(new_card, store, settings):
    twice = [passage(1, "p2-c1", 5), passage(1, "p2-c1", 5)]
    client = client_with([text(label())])
    final_call(new_card, evidence_for(store, twice), QUESTION, client, settings)
    prompt = chat_calls(client)[0]["messages"][1]["content"]
    assert prompt.count("[1/p2-c1 p.2]") == 1


def test_comparison_failed_is_a_step_failure():
    assert issubclass(ComparisonFailed, StepFailed)
