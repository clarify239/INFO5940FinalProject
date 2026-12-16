import pytest
from research_tracker.agent import comparison
from research_tracker.agent.comparison import LoopState, classify, run_loop, trim
from research_tracker.agent.tools import ToolBox
from research_tracker.errors import ModelError, OutputLimitReached
from research_tracker.model_client.base import Message, ModelReply, chat_payload
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.settings import load_settings
from research_tracker.agent.prompts import loop_messages
from tests.u3_comparison.conftest import (
    QUESTION,
    chat_calls,
    cite,
    client_with,
    label,
    lookup,
    text,
    tool,
    tools_reply,
)

CARD_EMBEDDING = [1.0, 0.0, 0.0, 0.0]
SEARCH = ("search_passages", {"query": "note review timing"})


def run(card, passages, store, client, settings):
    return classify(card, passages, CARD_EMBEDDING, QUESTION, store, client, settings)


def first_prompt(client):
    return chat_calls(client)[0]["messages"][1]["content"]


def test_seeds_are_most_similar_relevant_papers(
    new_card, new_passages, store, settings
):
    client = client_with([lookup(), text(label())])
    run(new_card, new_passages, store, client, settings)
    prompt = first_prompt(client)
    first = prompt.index("Paper 1: Spacing Notes")
    second = prompt.index("Paper 2: Review Timing Again")
    third = prompt.index("Paper 3: Attending Lectures")
    assert first < second < third
    assert "Garden Soil" not in prompt and "Paper 4" not in prompt
    assert "a quoted sentence" not in prompt
    assert "Section 1: Note review timing" in prompt
    assert "Existing sections:" in prompt


def test_seed_count_setting(new_card, new_passages, store):
    settings = load_settings({"seed_count": 1}, env_file=None)
    client = client_with([lookup(), text(label())])
    run(new_card, new_passages, store, client, settings)
    prompt = first_prompt(client)
    assert "Paper 1: Spacing Notes" in prompt and "Paper 2:" not in prompt


def test_question_passages_only_without_findings(
    new_card, empty_card, new_passages, store, settings
):
    client = client_with([lookup(), text(label())])
    run(new_card, new_passages, store, client, settings)
    assert "closest to the research question" not in first_prompt(client)
    value = label("not_relevant", citations=[cite("NEW", "p2-c1")])
    client = client_with([lookup(), text(value)])
    assert run(empty_card, new_passages, store, client, settings).kind == (
        "not_relevant"
    )
    assert "closest to the research question" in first_prompt(client)


def seed_tokens(card, store, seeds, settings):
    tools = ToolBox(store, None, FakeModelClient(), settings, 1)
    views = comparison.seed_views(seeds, tools.sections)
    messages = loop_messages(QUESTION, card, list(tools.sections.values()), views, [])
    return comparison.tokens(messages, settings, tools.specs)


def test_least_similar_seeds_dropped_to_fit(new_card, new_passages, store, settings):
    seeds = store.similar_cards(CARD_EMBEDDING, {1, 2, 3}, 3)
    one = seed_tokens(new_card, store, seeds[:1], settings)
    reserve = comparison.RESERVE_BYTES // 2
    small = load_settings({"context_length": one + reserve + 2048 + 512}, env_file=None)
    client = client_with([lookup(), text(label())])
    run(new_card, new_passages, store, client, small)
    prompt = first_prompt(client)
    assert "Paper 1: Spacing Notes" in prompt and "Paper 2:" not in prompt


def test_one_seed_that_cannot_fit_fails(new_card, new_passages, store, settings):
    tight = load_settings({"context_length": 2048 + 512 + 100}, env_file=None)
    client = client_with([])
    with pytest.raises(comparison.ComparisonFailed):
        run(new_card, new_passages, store, client, tight)
    assert chat_calls(client) == []


def test_label_on_the_last_allowed_call(new_card, new_passages, store, settings):
    replies = [tool(*SEARCH)] * 5 + [text(label())]
    client = client_with(replies)
    assert run(new_card, new_passages, store, client, settings).kind == "adds_to"
    assert len(chat_calls(client)) == 6


def test_cap_reached_moves_to_final_call(new_card, new_passages, store, settings):
    replies = [tool(*SEARCH)] * 6 + [text(label())]
    client = client_with(replies)
    run(new_card, new_passages, store, client, settings)
    calls = chat_calls(client)
    assert len(calls) == 7
    assert calls[6]["tools"] == [] and calls[6]["schema"] is not None


def test_every_failure_counts_and_three_in_a_row_end_the_loop(
    new_card, new_passages, store, settings
):
    replies = [
        ModelError("timeout"),
        OutputLimitReached("cut"),
        text("not json"),
        text(label()),
    ]
    client = client_with(replies)
    run(new_card, new_passages, store, client, settings)
    calls = chat_calls(client)
    assert len(calls) == 4
    assert calls[3]["tools"] == []


def test_reask_messages(new_card, new_passages, store, settings):
    replies = [ModelError("down"), lookup(), text("not json"), text(label())]
    client = client_with(replies)
    run(new_card, new_passages, store, client, settings)
    calls = chat_calls(client)
    second = calls[1]["messages"][-1]
    assert second["role"] == "user"
    assert second["content"].startswith("Your last reply could not be used. ")
    third = calls[3]["messages"]
    assert third[-2] == {
        "role": "assistant",
        "content": "not json",
        "tool_calls": [],
        "tool_call_id": None,
    }
    assert "not valid classification JSON" in third[-1]["content"]


def test_good_turn_resets_the_reask_count(new_card, new_passages, store, settings):
    replies = [
        text("bad"),
        text("bad"),
        tool(*SEARCH),
        text("bad"),
        text("bad"),
        text(label()),
    ]
    client = client_with(replies)
    assert run(new_card, new_passages, store, client, settings).kind == "adds_to"
    assert len(chat_calls(client)) == 6


def test_bad_tool_call_reported_in_tool_result(new_card, new_passages, store, settings):
    replies = [tool("delete_paper", {}), lookup(), text(label())]
    client = client_with(replies)
    run(new_card, new_passages, store, client, settings)
    messages = chat_calls(client)[1]["messages"]
    assert messages[-1]["role"] == "tool"
    assert messages[-1]["content"] == "Error: unknown tool name. The tool was not run."


def test_three_bad_tool_turns_end_the_loop(new_card, new_passages, store, settings):
    bad = tool("read_card", {"paper_id": 4})
    client = client_with([bad, bad, bad, text(label())])
    run(new_card, new_passages, store, client, settings)
    assert len(chat_calls(client)) == 4


def test_fourth_tool_call_in_a_turn_is_refused(new_card, new_passages, store, settings):
    many = tools_reply(
        SEARCH, SEARCH, ("list_sections", {}), ("read_card", {"paper_id": 1})
    )
    client = client_with([many, text(label())])
    run(new_card, new_passages, store, client, settings)
    messages = chat_calls(client)[1]["messages"]
    results = [message for message in messages if message["role"] == "tool"]
    assert len(results) == 4
    assert results[3]["content"].startswith("Error: too many tool calls")
    assert "<<<SOURCE>>>" in results[0]["content"]


def find_unseen(store, new_passages, settings):
    # fake embeddings are hash based, so look for a query that reaches a page 2 chunk.
    probe = ToolBox(store, new_passages, FakeModelClient(), settings, 1)
    for number in range(50):
        query = f"saved evidence query {number}"
        for item in probe.call("search_passages", {"query": query, "k": 1}):
            if item["chunk_id"] == "p2-c1":
                return query, item
    raise AssertionError("no query reached a page 2 chunk")


def addition_citing(item):
    section_id = 2 if item["paper_id"] == 3 else 1
    citations = [cite("NEW"), cite(item["paper_id"], "p2-c1")]
    return label(section_id=section_id, citations=citations)


def test_unseen_citation_is_reasked(new_card, new_passages, store, settings):
    unseen = label(citations=[cite("NEW"), cite(2, "p2-c1")])
    client = client_with([lookup(), text(unseen), text(label())])
    assert run(new_card, new_passages, store, client, settings).kind == "adds_to"
    reask = chat_calls(client)[2]["messages"][-1]["content"]
    assert "cited a passage you were not shown" in reask


def test_tool_results_become_citable(new_card, new_passages, store, settings):
    query, item = find_unseen(store, new_passages, settings)
    value = addition_citing(item)
    # three failed loop turns, then three failed final calls.
    client = client_with([text(value)] * 6)
    with pytest.raises(comparison.ComparisonFailed):
        run(new_card, new_passages, store, client, settings)
    search = ("search_passages", {"query": query, "k": 1})
    client = client_with([tool(*search), text(value)])
    result = run(new_card, new_passages, store, client, settings)
    assert result.citations[1].pdf_page == 2


def test_trimming_stubs_oldest_result_and_keeps_it_citable(
    new_card, new_passages, store, settings
):
    seeds = store.similar_cards(CARD_EMBEDDING, {1, 2, 3}, 3)
    base = seed_tokens(new_card, store, seeds, settings)
    small = load_settings({"context_length": base + 1600 + 2048 + 512}, env_file=None)
    query, item = find_unseen(store, new_passages, settings)
    first = ("search_passages", {"query": query, "k": 1})
    value = addition_citing(item)
    replies = [tool(*first)] + [tool(*SEARCH)] * 4 + [text(value)]
    client = client_with(replies)
    result = run(new_card, new_passages, store, client, small)
    assert result.citations[1].chunk_id == "p2-c1"
    expected = f"[earlier result removed: passages {item['paper_id']}/p2-c1]"
    last = chat_calls(client)[-1]["messages"]
    stubs = [m for m in last if (m["content"] or "").startswith("[earlier result")]
    assert stubs and stubs[0]["content"] == expected
    for call in chat_calls(client):
        payload = chat_payload(small, [Message(**m) for m in call["messages"]])
        assert comparison.estimate_tokens(payload) <= small.input_budget


def test_trim_returns_false_when_nothing_can_go(settings, store):
    tools = ToolBox(store, None, FakeModelClient(), settings, 1)
    huge = Message(role="user", content="x" * 20000)
    assert trim(LoopState(messages=[huge]), tools, settings) is False


def test_run_loop_returns_none_without_label(new_card, new_passages, store, settings):
    tools = ToolBox(store, new_passages, FakeModelClient(), settings, 1)
    seeds = store.similar_cards(CARD_EMBEDDING, {1, 2, 3}, 3)
    client = client_with([text("bad")] * 3)
    assert run_loop(new_card, seeds, tools, QUESTION, client, settings) is None


@pytest.mark.parametrize("thinking, effort", [(False, "none"), (True, "medium")])
def test_thinking_setting(new_card, store, thinking, effort):
    settings = load_settings({"thinking": thinking}, env_file=None)
    tools = ToolBox(store, None, FakeModelClient(), settings, 1)
    messages = loop_messages(QUESTION, new_card, [], [], [])
    payload = chat_payload(settings, messages, tools.specs)
    assert payload["reasoning_effort"] == effort


def test_reply_with_both_tool_calls_and_text_runs_tools(
    new_card, new_passages, store, settings
):
    both = tool(*SEARCH).model_copy(update={"content": "thinking aloud"})
    client = client_with([both, text(label())])
    run(new_card, new_passages, store, client, settings)
    assistant = chat_calls(client)[1]["messages"][2]
    assert assistant["content"] is None and assistant["tool_calls"]


def test_empty_reply_is_a_failed_turn(new_card, new_passages, store, settings):
    client = client_with([lookup(), ModelReply(content=None), text(label())])
    assert run(new_card, new_passages, store, client, settings).kind == "adds_to"
    assert len(chat_calls(client)) == 3


def test_label_before_any_lookup_is_reasked(new_card, new_passages, store, settings):
    client = client_with([text(label()), lookup(), text(label())])
    assert run(new_card, new_passages, store, client, settings).kind == "adds_to"
    calls = chat_calls(client)
    assert len(calls) == 3
    assert "call at least one listed tool" in calls[1]["messages"][-1]["content"]


def test_failed_lookup_does_not_count(new_card, new_passages, store, settings):
    replies = [
        tool("read_card", {"paper_id": 4}),
        text(label()),
        lookup(),
        text(label()),
    ]
    client = client_with(replies)
    assert run(new_card, new_passages, store, client, settings).kind == "adds_to"
    assert len(chat_calls(client)) == 4


def test_labels_without_lookup_end_in_the_final_call(
    new_card, new_passages, store, settings
):
    client = client_with([text(label())] * 4)
    assert run(new_card, new_passages, store, client, settings).kind == "adds_to"
    calls = chat_calls(client)
    assert len(calls) == 4
    assert calls[3]["tools"] == [] and calls[3]["schema"] is not None
