import json
import httpx
import pytest
from pydantic import BaseModel
from research_tracker.errors import ModelError, OutputLimitReached
from research_tracker.model_client.base import (
    Message,
    ToolCall,
    ToolSpec,
    chat_payload,
    estimate_tokens,
)
from research_tracker.model_client.ollama import OllamaClient
from research_tracker.settings import load_settings


class Answer(BaseModel):
    answer: str


def make_client(handler):
    return OllamaClient(
        load_settings(env_file=None),
        http_client=httpx.Client(
            transport=httpx.MockTransport(handler), trust_env=False
        ),
    )


def chat_response(message, finish="stop"):
    return httpx.Response(
        200,
        json={
            "id": "chat-test",
            "object": "chat.completion",
            "created": 0,
            "model": "test",
            "choices": [{"index": 0, "message": message, "finish_reason": finish}],
        },
    )


def test_schema_and_tool_history():
    seen = []

    def handler(request):
        body = json.loads(request.content)
        seen.append(body)
        return chat_response({"role": "assistant", "content": '{"answer":"ok"}'})

    client = make_client(handler)
    history = [
        Message(
            role="assistant",
            tool_calls=[
                ToolCall(id="call-1", name="read_card", arguments='{"paper_id":1}')
            ],
        ),
        Message(role="tool", content="evidence", tool_call_id="call-1"),
    ]
    reply = client.chat(
        "comparison",
        history,
        tools=[
            ToolSpec(
                name="read_card",
                description="Read saved card",
                parameters={"type": "object"},
            )
        ],
        schema=Answer,
    )
    assert Answer.model_validate_json(reply.content).answer == "ok"
    body = seen[0]
    assert body["messages"][0]["tool_calls"][0]["id"] == "call-1"
    assert body["messages"][1]["tool_call_id"] == "call-1"
    assert body["response_format"]["json_schema"]["name"] == "Answer"
    assert body["max_tokens"] == 2048 and body["reasoning_effort"] == "none"
    assert len(seen) == 1
    client.close()


def test_raw_tool_arguments():
    client = make_client(
        lambda request: chat_response(
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call-2",
                        "type": "function",
                        "function": {"name": "read_card", "arguments": "{bad-json"},
                    }
                ],
            },
            "tool_calls",
        )
    )
    reply = client.chat("comparison", [Message(role="user", content="Find evidence")])
    assert (
        reply.tool_calls[0].arguments == "{bad-json"
        and reply.tool_calls[0].id == "call-2"
    )
    client.close()


@pytest.mark.parametrize("status", [429, 500, 503])
def test_safe_single_attempt(status):
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(
            status, json={"error": {"message": "SECRET PAPER CONTENT"}}
        )

    client = make_client(handler)
    with pytest.raises(ModelError) as error:
        client.chat("card", [Message(role="user", content="private")])
    assert (
        len(seen) == 1
        and "SECRET" not in str(error.value)
        and "private" not in str(error.value)
    )
    client.close()


def test_timeout_is_one_attempt():
    seen = []

    def handler(request):
        seen.append(request)
        raise httpx.ReadTimeout("SECRET", request=request)

    client = make_client(handler)
    with pytest.raises(ModelError):
        client.chat("card", [])
    assert len(seen) == 1
    client.close()


def test_oversized_request():
    seen = []
    client = make_client(lambda request: seen.append(request))
    with pytest.raises(ModelError):
        client.chat("card", [Message(role="user", content="x" * 20000)])
    assert not seen
    client.close()


def content_at_budget(extra_bytes):
    settings = load_settings(env_file=None)
    empty = chat_payload(settings, [Message(role="user", content="")])
    empty_size = len(json.dumps(empty, ensure_ascii=False).encode("utf-8"))
    length = settings.input_budget * 2 - empty_size + extra_bytes
    return "x" * length


def test_budget_boundary_uses_two_bytes_per_token():
    seen = []

    def handler(request):
        seen.append(request)
        return chat_response({"role": "assistant", "content": "ok"})

    client = make_client(handler)
    client.chat("card", [Message(role="user", content=content_at_budget(0))])
    assert len(seen) == 1
    with pytest.raises(ModelError):
        client.chat("card", [Message(role="user", content=content_at_budget(1))])
    assert len(seen) == 1
    client.close()


def test_estimate_rounds_up():
    assert estimate_tokens({}) == 1
    assert estimate_tokens({"a": ""}) == 5


def test_embedding_limit_is_separate():
    seen = []

    def handler(request):
        seen.append(request)
        data = [{"object": "embedding", "index": 0, "embedding": [1.0, 0.0]}]
        return httpx.Response(
            200, json={"object": "list", "model": "embedding", "data": data}
        )

    client = make_client(handler)
    assert client.embed(["x" * 2048]) == [[1.0, 0.0]]
    with pytest.raises(ModelError):
        client.embed(["x" * 2049])
    with pytest.raises(ModelError):
        client.embed(["é" * 1025])
    assert len(seen) == 1
    client.close()


def test_truncated_output():
    client = make_client(
        lambda request: chat_response(
            {"role": "assistant", "content": "partial"}, "length"
        )
    )
    with pytest.raises(OutputLimitReached):
        client.chat("card", [])
    client.close()


def test_embedding_order():
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "object": "list",
                "model": "embedding",
                "data": [
                    {"object": "embedding", "index": 1, "embedding": [0.0, 1.0]},
                    {"object": "embedding", "index": 0, "embedding": [1.0, 0.0]},
                ],
            },
        )

    client = make_client(handler)
    assert client.embed(["first", "second"]) == [[1, 0], [0, 1]]
    assert seen[0]["input"] == ["first", "second"]
    client.close()


@pytest.mark.parametrize("vectors", [[[1.0]], [[1.0], [1.0, 2.0]], [[], []]])
def test_bad_embedding_batches_rejected(vectors):
    client = make_client(
        lambda request: httpx.Response(
            200,
            json={
                "object": "list",
                "model": "embedding",
                "data": [
                    {"object": "embedding", "index": i, "embedding": v}
                    for i, v in enumerate(vectors)
                ],
            },
        )
    )
    with pytest.raises(ModelError):
        client.embed(["first", "second"])
    client.close()


def test_nonfinite_embedding_rejected():
    from research_tracker.model_client.base import validate_vectors

    with pytest.raises(ModelError):
        validate_vectors([[float("nan")]], 1)


def test_redirect_does_not_leave_loopback():
    seen = []

    def handler(request):
        seen.append(str(request.url))
        return httpx.Response(302, headers={"Location": "https://example.com/private"})

    client = make_client(handler)
    with pytest.raises(ModelError):
        client.chat("card", [])
    assert len(seen) == 1
    assert seen[0].startswith("http://localhost:11434/")
    client.close()


def test_duplicate_embedding_index():
    data = [
        {"object": "embedding", "index": 0, "embedding": [1.0]},
        {"object": "embedding", "index": 0, "embedding": [2.0]},
    ]

    def handler(request):
        return httpx.Response(
            200, json={"object": "list", "model": "embedding", "data": data}
        )

    client = make_client(handler)
    with pytest.raises(ModelError):
        client.embed(["first", "second"])
    client.close()
