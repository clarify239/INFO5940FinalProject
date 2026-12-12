import json
import httpx
from openai import OpenAI, OpenAIError
from pydantic import BaseModel, ValidationError
from research_tracker.errors import ModelError
from research_tracker.settings import Settings
from research_tracker.model_client.base import (
    Message,
    ModelReply,
    ToolCall,
    ToolSpec,
    validate_vectors,
)


def _message(message: Message) -> dict:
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


class OllamaClient:
    def __init__(self, settings: Settings, *, http_client: httpx.Client | None = None):
        self.settings = settings
        self._http = http_client or httpx.Client(
            follow_redirects=False, trust_env=False
        )
        self._client = OpenAI(
            base_url=settings.ollama_base_url,
            api_key="ollama",
            max_retries=0,
            timeout=settings.timeout_seconds,
            http_client=self._http,
        )

    def close(self) -> None:
        self._client.close()

    def chat(
        self,
        step: str,
        messages: list[Message],
        *,
        tools: list[ToolSpec] | None = None,
        schema: type[BaseModel] | None = None,
    ) -> ModelReply:
        serialized = []
        for message in messages:
            serialized.append(_message(message))
        kwargs = {
            "model": self.settings.model_name,
            "messages": serialized,
            "max_tokens": self.settings.output_tokens,
            "stream": False,
            "reasoning_effort": "medium" if self.settings.thinking else "none",
        }
        if tools:
            kwargs["tools"] = [
                {"type": "function", "function": t.model_dump()} for t in tools
            ]
        if schema:
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": schema.__name__,
                    "schema": schema.model_json_schema(),
                    "strict": True,
                },
            }
        # conservative utf-8 byte ceiling, not an exact tokenizer. later units batch sources.
        size = len(json.dumps(kwargs, ensure_ascii=False).encode("utf-8"))
        if size > self.settings.input_budget:
            raise ModelError(
                "Request exceeds the conservative input budget. Reduce passages or tool history."
            )
        try:
            response = self._client.chat.completions.create(**kwargs)
            choice = response.choices[0]
            if choice.finish_reason == "length":
                raise ModelError(
                    "Model output reached its token limit. Reduce the request or revise output settings."
                )
            calls = []
            for call in choice.message.tool_calls or []:
                calls.append(
                    ToolCall(
                        id=call.id,
                        name=call.function.name,
                        arguments=call.function.arguments,
                    )
                )
            return ModelReply(
                content=choice.message.content,
                tool_calls=calls,
                finish_reason=choice.finish_reason,
            )
        except (
            OpenAIError,
            ValidationError,
            IndexError,
            AttributeError,
            TypeError,
        ) as exc:
            raise ModelError(
                f"Local model request failed ({type(exc).__name__}). Check Ollama, local weights and API compatibility."
            ) from None

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        for text in texts:
            if len(text.encode("utf-8")) > self.settings.input_budget:
                raise ModelError(
                    "Embedding text exceeds the conservative input budget. Split the source first."
                )
        try:
            reply = self._client.embeddings.create(
                model=self.settings.embedding_model,
                input=texts,
                encoding_format="float",
            )
            ordered = sorted(reply.data, key=lambda v: v.index)
            if [v.index for v in ordered] != list(range(len(texts))):
                raise ModelError(
                    "Embedding response indexes do not match the requested batch."
                )
            return validate_vectors([v.embedding for v in ordered], len(texts))
        except (OpenAIError, ValidationError, AttributeError, TypeError) as exc:
            raise ModelError(
                f"Local embedding request failed ({type(exc).__name__}). Check Ollama and local embedding weights."
            ) from None
