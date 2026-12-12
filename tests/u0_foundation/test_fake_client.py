import pytest
from research_tracker.errors import ModelError, ScriptExhausted
from research_tracker.model_client.base import Message, ModelReply
from research_tracker.model_client.fake import FakeModelClient


def test_step_scripts():
    client = FakeModelClient(
        {
            "card": [ModelReply(content="one"), ModelReply(content="two")],
            "comparison": [ModelReply(content="label")],
        }
    )
    assert client.chat("card", []).content == "one"
    assert client.chat("comparison", []).content == "label"
    assert client.chat("card", []).content == "two"
    with pytest.raises(ScriptExhausted):
        client.chat("card", [])


def test_error_consumes_one_response():
    client = FakeModelClient(
        {"card": [ModelError("timeout"), ModelReply(content="next")]}
    )
    with pytest.raises(ModelError):
        client.chat("card", [])
    assert client.chat("card", []).content == "next"


def test_call_history_is_a_snapshot():
    client = FakeModelClient({"card": [ModelReply(content="one")]})
    messages = [Message(role="user", content="original")]
    client.chat("card", messages)
    messages[0].content = "changed"
    history = client.calls
    history[0]["messages"][0]["content"] = "tampered"
    assert client.calls[0]["messages"][0]["content"] == "original"


def test_embeddings_are_stable_and_separated():
    client = FakeModelClient(dimension=5)
    vectors = client.embed(["alpha", "beta"])
    assert vectors == client.embed(["alpha", "beta"])
    assert vectors[0] != vectors[1] and len(vectors[0]) == 5
