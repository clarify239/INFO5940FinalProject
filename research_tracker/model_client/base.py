import math
from typing import Literal, Protocol
from pydantic import BaseModel, Field, model_validator
from research_tracker.models import Record, Nonblank
from research_tracker.errors import ModelError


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
