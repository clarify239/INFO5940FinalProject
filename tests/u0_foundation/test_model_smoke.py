"""explicit opt-in capability checks. these do not measure paper-label quality."""

import pytest
from pydantic import BaseModel
from research_tracker.model_client.base import Message, ToolSpec
from research_tracker.model_client.ollama import OllamaClient
from research_tracker.settings import load_settings

pytestmark = pytest.mark.model


@pytest.fixture
def real_client():
    client = OllamaClient(load_settings())
    yield client
    client.close()


class Probe(BaseModel):
    answer: str


def test_live_chat(real_client):
    reply = real_client.chat(
        "smoke", [Message(role="user", content="Reply with the word ready.")]
    )
    assert reply.content and "ready" in reply.content.lower()


def test_live_embeddings(real_client):
    vectors = real_client.embed(["Research question", "A different research method"])
    assert len(vectors) == 2 and len(vectors[0]) > 0 and vectors[0] != vectors[1]


def test_live_schema(real_client):
    reply = real_client.chat(
        "smoke",
        [Message(role="user", content="Return an object with answer set to ready.")],
        schema=Probe,
    )
    assert Probe.model_validate_json(reply.content).answer.lower() == "ready"


def test_live_tool_exchange(real_client):
    tool = ToolSpec(
        name="read_card",
        description="Read a saved card by its integer paper_id.",
        parameters={
            "type": "object",
            "properties": {"paper_id": {"type": "integer"}},
            "required": ["paper_id"],
        },
    )
    messages = [
        Message(role="user", content="Call read_card for paper_id 1 before answering.")
    ]
    first = real_client.chat("smoke", messages, tools=[tool])
    assert first.tool_calls and first.tool_calls[0].name == "read_card"
    import json

    assert json.loads(first.tool_calls[0].arguments) == {"paper_id": 1}
    messages.append(
        Message(role="assistant", content=first.content, tool_calls=first.tool_calls)
    )
    for call in first.tool_calls:
        assert call.name == "read_card" and json.loads(call.arguments) == {
            "paper_id": 1
        }
        messages.append(
            Message(
                role="tool",
                tool_call_id=call.id,
                content='{"title":"Synthetic capability probe"}',
            )
        )
    final = real_client.chat("smoke", messages)
    assert final.content and not final.tool_calls
