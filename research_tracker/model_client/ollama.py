import httpx
from openai import OpenAI, OpenAIError
from pydantic import BaseModel, ValidationError
from research_tracker.errors import ModelError, OllamaUnavailable, OutputLimitReached
from research_tracker.settings import Settings
from research_tracker.model_client.base import (
    Message,
    ModelReply,
    ToolCall,
    ToolSpec,
    chat_payload,
    estimate_tokens,
    validate_vectors,
)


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

    def check_ready(self) -> None:
        address = self.settings.ollama_base_url.removesuffix("/v1")
        try:
            reply = self._client.models.list(timeout=3)
            names = {item.id for item in reply.data}
            expected_chat = self.settings.model_name
            expected_embed = self.settings.embedding_model
            chat_names = {expected_chat, expected_chat + ":latest"}
            embed_names = {expected_embed, expected_embed + ":latest"}
            if not chat_names & names:
                raise OllamaUnavailable(
                    f"The model {expected_chat} is not installed. Run: "
                    f"ollama create {expected_chat} -f Modelfile"
                )
            if not embed_names & names:
                raise OllamaUnavailable(
                    f"The model {expected_embed} is not installed. "
                    f"Run: ollama pull {expected_embed}"
                )
        except OllamaUnavailable:
            raise
        except (OpenAIError, httpx.HTTPError, AttributeError, TypeError):
            raise OllamaUnavailable(
                f"Cannot reach Ollama at {address}. Start Ollama and try again."
            ) from None

    def chat(
        self,
        step: str,
        messages: list[Message],
        *,
        tools: list[ToolSpec] | None = None,
        schema: type[BaseModel] | None = None,
    ) -> ModelReply:
        kwargs = chat_payload(self.settings, messages, tools, schema)
        if estimate_tokens(kwargs) > self.settings.input_budget:
            raise ModelError(
                "Request exceeds the conservative input budget. Reduce passages or tool history."
            )
        try:
            response = self._client.chat.completions.create(**kwargs)
            choice = response.choices[0]
            if choice.finish_reason == "length":
                raise OutputLimitReached(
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
            if len(text.encode("utf-8")) > self.settings.embedding_input_bytes:
                raise ModelError(
                    "Embedding text exceeds the embedding input limit. Split the source first."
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
