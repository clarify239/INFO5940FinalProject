from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from research_tracker.jobs import ThreadedJobRunner
from research_tracker.model_client.base import ModelClient
from research_tracker.model_client.ollama import OllamaClient
from research_tracker.processor import Processor
from research_tracker.settings import Settings, load_settings
from research_tracker.storage.store import TrackerStore
from research_tracker.web.errors import register_error_handlers
from research_tracker.web.routes import build_routes
from research_tracker.web.security import host_middleware


TEMPLATES = Jinja2Templates(directory=str(Path(__file__).parent / "web" / "templates"))
STATIC_DIR = Path(__file__).parent / "web" / "static"
log = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    client: ModelClient | None = None,
    ollama_check=None,
) -> FastAPI:
    application = FastAPI(
        title="Research Tracker",
        lifespan=None,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    application.state.settings = settings
    application.state.model_client = client
    application.state.store = None
    application.state.runner = None

    host_middleware(application)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        current = settings or load_settings()
        app.state.settings = current

        if client is None:
            model = OllamaClient(current)
            app.state.model_client = model
        else:
            model = client
            app.state.model_client = model

        store = TrackerStore(current)
        app.state.store = store
        store.cleanup_uncommitted()

        tracker = store.get_tracker()
        if tracker is not None:
            try:
                store.write_tracker_md(tracker.tracker_id)
            except Exception:
                log.warning(
                    "tracker.md could not be regenerated at startup", exc_info=True
                )

        processor = Processor(store, model, current)
        runner = ThreadedJobRunner(processor, store)
        app.state.runner = runner
        check = ollama_check or (lambda: model.check_ready())
        build_routes(
            app,
            store,
            runner,
            processor,
            model,
            current,
            TEMPLATES,
            check,
        )
        runner.start()

        try:
            yield
        finally:
            runner.stop(timeout=5)
            if client is None and isinstance(model, OllamaClient):
                model.close()
            store.close()

    application.router.lifespan_context = lifespan

    application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    register_error_handlers(application, TEMPLATES)
    return application


def get_model_client(application: FastAPI) -> ModelClient:
    if application.state.model_client is None:
        application.state.model_client = OllamaClient(application.state.settings)
    return application.state.model_client


def setup_routes(application: FastAPI) -> None:
    settings = application.state.settings
    store = application.state.store
    runner = application.state.runner
    client = application.state.model_client
    if settings is None or store is None or runner is None:
        return
    processor = Processor(store, client, settings)
    check = lambda: client.check_ready()
    build_routes(
        application,
        store,
        runner,
        processor,
        client,
        settings,
        TEMPLATES,
        check,
    )


app = create_app()
