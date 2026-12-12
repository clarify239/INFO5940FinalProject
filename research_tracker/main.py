from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
from research_tracker.settings import Settings, load_settings
from research_tracker.model_client.base import ModelClient
from research_tracker.model_client.ollama import OllamaClient

TEMPLATES = Jinja2Templates(directory=str(Path(__file__).parent / "web" / "templates"))


def create_app(
    settings: Settings | None = None, client: ModelClient | None = None
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        application.state.settings = settings or load_settings()
        application.state.model_client = client
        try:
            yield
        finally:
            owned = application.state.model_client
            if client is None and isinstance(owned, OllamaClient):
                owned.close()

    application = FastAPI(
        title="Research Tracker",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    application.state.model_client = client

    @application.get("/", response_class=None)
    def foundation(request: Request):
        configuration = (
            getattr(application.state, "settings", None) or settings or load_settings()
        )
        return TEMPLATES.TemplateResponse(
            request=request,
            name="foundation.html",
            context={"stage": "Foundation", "model_name": configuration.model_name},
        )

    return application


def get_model_client(application: FastAPI) -> ModelClient:
    if application.state.model_client is None:
        application.state.model_client = OllamaClient(application.state.settings)
    return application.state.model_client


app = create_app()
