from collections import deque
from copy import deepcopy
from hashlib import sha256
from pydantic import BaseModel
from research_tracker.errors import OllamaUnavailable, ScriptExhausted
from research_tracker.model_client.base import (
    Message,
    ModelReply,
    ToolSpec,
    validate_vectors,
)


class FakeModelClient:
    def __init__(
        self,
        scripts: dict[str, list[ModelReply | Exception]] | None = None,
        dimension: int = 4,
        ready_error: OllamaUnavailable | None = None,
    ):
        if dimension <= 0:
            raise ValueError("fake embedding dimension must be positive")
        self.dimension = dimension
        self.ready_error = ready_error
        self._scripts = {}
        for step, items in (scripts or {}).items():
            self._scripts[step] = deque(deepcopy(items))
        self._calls = []

    @property
    def calls(self) -> tuple[dict, ...]:
        return tuple(deepcopy(self._calls))

    def check_ready(self) -> None:
        if self.ready_error is not None:
            raise self.ready_error

    def chat(
        self,
        step: str,
        messages: list[Message],
        *,
        tools: list[ToolSpec] | None = None,
        schema: type[BaseModel] | None = None,
    ) -> ModelReply:
        self._calls.append(
            {
                "step": step,
                "messages": [m.model_dump() for m in messages],
                "tools": [t.model_dump() for t in tools or []],
                "schema": schema.model_json_schema() if schema else None,
            }
        )
        queue = self._scripts.get(step)
        if not queue:
            raise ScriptExhausted(f"No scripted response remains for step {step}.")
        result = queue.popleft()
        if isinstance(result, Exception):
            raise result
        return result.model_copy(deep=True)

    def embed(self, texts: list[str]) -> list[list[float]]:
        self._calls.append({"step": "embedding", "texts": list(texts)})
        vectors = []
        for text in texts:
            raw = sha256(text.encode()).digest()
            vector = []
            for index in range(self.dimension):
                vector.append((raw[index % len(raw)] + 1) / 256)
            vectors.append(vector)
        return validate_vectors(vectors, len(texts))
