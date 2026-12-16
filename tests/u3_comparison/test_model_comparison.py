import json
import pytest
from research_tracker.agent.comparison import classify
from research_tracker.agent.prompts import loop_messages
from research_tracker.agent.tools import ToolBox
from research_tracker.agent.validation import InvalidOutput, parse_label
from research_tracker.indexer import InMemoryPassages, embed_text
from research_tracker.model_client.base import Message
from research_tracker.model_client.ollama import OllamaClient
from research_tracker.models import Classification, PassageRef
from research_tracker.settings import load_settings
from tests.fakes.fake_store import FakeTrackerStore
from tests.u3_comparison.conftest import (
    NEW_PAGES,
    QUESTION,
    make_card,
    make_draft,
    new_angle,
    page_chunks,
)

pytestmark = pytest.mark.model

JSON_RUNS = 10
MAX_MESSY = 2


class CountingClient:
    def __init__(self, inner):
        self.inner = inner
        self.chats = 0
        self.tool_turns = 0

    def chat(self, step, messages, **options):
        self.chats += 1
        reply = self.inner.chat(step, messages, **options)
        if reply.tool_calls:
            self.tool_turns += 1
        return reply

    def embed(self, texts):
        return self.inner.embed(texts)


def live(thinking):
    settings = load_settings({"thinking": thinking})
    return OllamaClient(settings), settings


def new_card():
    references = [
        PassageRef(paper_id="NEW", chunk_id="p1-c1", pdf_page=1),
        PassageRef(paper_id="NEW", chunk_id="p2-c1", pdf_page=2),
    ]
    return make_card(
        "Review Soon",
        references,
        methods="A field experiment with three hundred first-year students.",
    )


def saved_tracker(client, settings):
    store = FakeTrackerStore()
    store.create_tracker(QUESTION)
    label, update = new_angle("Note review timing")
    card_text = "Weekly review of notes raised final exam scores."
    vector = embed_text(card_text, client, settings)
    store.commit(1, make_draft("Spacing Notes", label, update, vector, client))
    return store


def new_paper(client):
    chunks = page_chunks(NEW_PAGES)
    vectors = client.embed([chunk.text for chunk in chunks])
    return InMemoryPassages(chunks, vectors, display_name="New paper")


def first_messages(store, client, settings):
    tools = ToolBox(store, new_paper(client), client, settings, 1)
    messages = loop_messages(
        QUESTION, new_card(), list(tools.sections.values()), [], []
    )
    return tools, messages


@pytest.mark.parametrize("thinking", [False, True])
def test_tool_calls_come_back_structured(thinking):
    # this checks the format only. whether the model chooses a tool is the loop's job.
    client, settings = live(thinking)
    store = saved_tracker(client, settings)
    tools = ToolBox(store, new_paper(client), client, settings, 1)
    messages = [
        Message(role="system", content="You can call the listed tools."),
        Message(
            role="user",
            content="Call the search_passages tool now with the query "
            "'weekly note review'. Do not answer in text.",
        ),
    ]
    reply = client.chat("comparing", messages, tools=tools.specs)
    client.close()
    print(f"\nthinking={thinking} tool_calls={[c.name for c in reply.tool_calls]}")
    assert reply.tool_calls, f"no structured tool call, text was: {reply.content!r}"
    names = {spec.name for spec in tools.specs}
    for call in reply.tool_calls:
        assert call.name in names
        assert isinstance(json.loads(call.arguments or "{}"), dict)
    assert "<tool_call>" not in (reply.content or "")


@pytest.mark.parametrize("thinking", [False, True])
def test_classification_json_in_text(thinking):
    client, settings = live(thinking)
    store = saved_tracker(client, settings)
    tools, messages = first_messages(store, client, settings)
    result = tools.call("search_passages", {"query": "weekly note review"})
    messages.append(
        Message(
            role="assistant",
            tool_calls=[
                {
                    "id": "call-1",
                    "name": "search_passages",
                    "arguments": '{"query": "weekly note review"}',
                }
            ],
        )
    )
    messages.append(
        Message(role="tool", tool_call_id="call-1", content=json.dumps(result))
    )
    messages.append(
        Message(
            role="user",
            content="You have enough evidence. Reply now with only the "
            "classification JSON and no tool calls.",
        )
    )
    messy = 0
    fenced = 0
    for run in range(JSON_RUNS):
        reply = client.chat("comparing", messages, tools=tools.specs)
        content = reply.content or ""
        if content.strip().startswith("```"):
            fenced += 1
        try:
            parse_label(content)
        except InvalidOutput:
            messy += 1
            print(
                f"\nmessy run {run}: tool_calls={len(reply.tool_calls)} {content[:200]!r}"
            )
    client.close()
    print(f"\nthinking={thinking} messy={messy}/{JSON_RUNS} fenced={fenced}")
    assert messy <= MAX_MESSY


@pytest.mark.parametrize("thinking", [False, True])
def test_full_classify_within_the_cap(thinking):
    inner, settings = live(thinking)
    client = CountingClient(inner)
    store = saved_tracker(inner, settings)
    card = new_card()
    vector = embed_text(card.findings[0].text, inner, settings)
    result = classify(card, new_paper(inner), vector, QUESTION, store, client, settings)
    inner.close()
    print(
        f"\nthinking={thinking} calls={client.chats} tool_turns={client.tool_turns} "
        f"kind={result.kind} "
        f"section={result.section_id} reason={result.reason!r}"
    )
    assert isinstance(result, Classification)
    assert client.chats <= settings.comparison_max_attempts
    # a loop label needs a lookup first, so the loop path always makes two calls.
    assert client.chats >= 2
