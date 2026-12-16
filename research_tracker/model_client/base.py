import json
import math
from typing import Literal, Protocol
from pydantic import BaseModel, Field, model_validator
from research_tracker.models import Record, Nonblank
from research_tracker.errors import ModelError
from research_tracker.settings import Settings


class ToolCall(Record):
    id: Nonblank
    name: Nonblank
    arguments: str


class Message(Record):
    role: Literal["system", "user", "assistant", "tool"]
    content: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    tool_call_id: str | None = None

    @model_validator(mode="after")
    def tool_identity(self):
        if self.role == "tool" and not self.tool_call_id:
            raise ValueError("tool results require the originating call ID")
        if self.role != "tool" and self.tool_call_id:
            raise ValueError("only tool results may set tool_call_id")
        if self.tool_calls and self.role != "assistant":
            raise ValueError("only assistant messages may contain tool calls")
        return self


class ToolSpec(Record):
    name: Nonblank
    description: str
    parameters: dict


class ModelReply(Record):
    content: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    finish_reason: str | None = None


class ModelClient(Protocol):
    def check_ready(self) -> None: ...
    def chat(
        self,
        step: str,
        messages: list[Message],
        *,
        tools: list[ToolSpec] | None = None,
        schema: type[BaseModel] | None = None,
    ) -> ModelReply: ...
    def embed(self, texts: list[str]) -> list[list[float]]: ...


def validate_vectors(vectors: list[list[float]], expected: int) -> list[list[float]]:
    if len(vectors) != expected:
        raise ModelError("Embedding batch returned the wrong number of vectors.")
    if not vectors and expected == 0:
        return []
    dimension = len(vectors[0]) if vectors else 0
    if dimension == 0:
        raise ModelError("Embedding vectors must be nonempty.")
    for vector in vectors:
        if len(vector) != dimension:
            raise ModelError("Embedding vectors must have consistent dimensions.")
        for value in vector:
            if not math.isfinite(value):
                raise ModelError("Embedding vectors must be finite.")
    return vectors


def message_dict(message: Message) -> dict:
    result = {"role": message.role, "content": message.content}
    if message.tool_call_id:
        result["tool_call_id"] = message.tool_call_id
    if not message.tool_calls:
        return result
    calls = []
    for call in message.tool_calls:
        function = {"name": call.name, "arguments": call.arguments}
        calls.append({"id": call.id, "type": "function", "function": function})
    result["tool_calls"] = calls
    return result


def chat_payload(
    settings: Settings,
    messages: list[Message],
    tools: list[ToolSpec] | None = None,
    schema: type[BaseModel] | None = None,
) -> dict:
    serialized = []
    for message in messages:
        serialized.append(message_dict(message))
    payload = {
        "model": settings.model_name,
        "messages": serialized,
        "max_tokens": settings.output_tokens,
        "stream": False,
        "reasoning_effort": "medium" if settings.thinking else "none",
    }
    if tools:
        payload["tools"] = [
            {"type": "function", "function": t.model_dump()} for t in tools
        ]
    if schema:
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": schema.__name__,
                "schema": schema.model_json_schema(),
                "strict": True,
            },
        }
    return payload


def estimate_tokens(payload: dict) -> int:
    # two utf-8 bytes per token covers the densest text measured on qwen3.
    size = len(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
    return math.ceil(size / 2)
