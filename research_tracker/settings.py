from pathlib import Path
from urllib.parse import urlsplit
from pydantic import Field, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from research_tracker.errors import SettingsError


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="RESEARCH_TRACKER_",
        env_file=".env",
        extra="forbid",
        allow_inf_nan=False,
    )
    model_name: str = "research-tracker-qwen3"
    embedding_model: str = "nomic-embed-text"
    ollama_base_url: str = "http://localhost:11434/v1"
    data_dir: Path = Path("data")
    context_length: int = Field(default=8192, gt=0)
    output_tokens: int = Field(default=2048, gt=0)
    safety_margin: int = Field(default=512, gt=0)
    timeout_seconds: float = Field(default=180, gt=0)
    thinking: bool = False
    comparison_cap: int = Field(default=6, ge=6, le=8)
    seed_count: int = Field(default=3, ge=1, le=3)
    final_attempts: int = Field(default=3, ge=3, le=3)
    step_retries: int = Field(default=2, ge=2, le=2)
    min_quote_words: int = Field(default=8, ge=8, le=8)
    max_papers: int = Field(default=10, ge=10, le=10)
    max_pdf_pages: int = Field(default=20, ge=20, le=20)
    max_upload_bytes: int = Field(
        default=25 * 1024 * 1024, ge=25 * 1024 * 1024, le=25 * 1024 * 1024
    )

    min_text_chars: int = Field(default=100, gt=0)
    chunk_bytes: int = Field(default=1200, ge=4, le=1200)
    chunk_overlap: int = Field(default=40, ge=0)
    embedding_batch: int = Field(default=8, ge=1, le=8)
    embedding_input_bytes: int = Field(default=2048, ge=4, le=2048)
    max_results: int = Field(default=10, ge=1, le=10)

    @field_validator("model_name", "embedding_model")
    @classmethod
    def local_model(cls, value: str) -> str:
        value = value.strip()
        if not value or "cloud" in value.lower() or "://" in value:
            raise ValueError("use an explicitly installed local model name")
        return value

    @field_validator("ollama_base_url")
    @classmethod
    def loopback(cls, value: str) -> str:
        endpoint = urlsplit(value)
        if endpoint.scheme != "http":
            raise ValueError("use HTTP for local Ollama")
        if endpoint.hostname not in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("Ollama must use a loopback hostname")
        if endpoint.port is None or endpoint.port <= 0:
            raise ValueError("Ollama requires an explicit positive port")
        if endpoint.username or endpoint.password:
            raise ValueError("Ollama URL must not contain credentials")
        if endpoint.query or endpoint.fragment:
            raise ValueError("Ollama URL must not contain a query or fragment")
        if endpoint.path.rstrip("/") != "/v1":
            raise ValueError("Ollama URL must use the /v1 path")
        return value.rstrip("/")

    @field_validator("data_dir")
    @classmethod
    def valid_path(cls, value: Path) -> Path:
        if value.exists() and not value.is_dir():
            raise ValueError("data_dir must be a directory")
        return value

    @model_validator(mode="after")
    def budget(self):
        if self.output_tokens + self.safety_margin >= self.context_length:
            raise ValueError(
                "context_length must leave input room after output_tokens and safety_margin"
            )
        if self.chunk_overlap >= self.chunk_bytes // 4:
            raise ValueError(
                "chunk_overlap must be smaller than the minimum full chunk length"
            )
        if self.embedding_input_bytes < self.chunk_bytes:
            raise ValueError("embedding_input_bytes must be at least chunk_bytes")
        return self

    @property
    def input_budget(self) -> int:
        return self.context_length - self.output_tokens - self.safety_margin

    @property
    def comparison_max_attempts(self) -> int:
        return self.comparison_cap + self.final_attempts


def load_settings(
    overrides: dict | None = None, *, env_file: str | Path | None = ".env"
) -> Settings:
    try:
        return Settings(_env_file=env_file, **(overrides or {}))
    except ValidationError as exc:
        fields = []
        for error in exc.errors():
            parts = []
            for part in error["loc"]:
                parts.append(str(part))
            fields.append(".".join(parts) or "context budget")
        names = ", ".join(fields)
        raise SettingsError(
            f"Invalid configuration for {names}. Check .env and the documented local settings."
        ) from None
