import logging
import time
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from research_tracker.errors import Busy, OllamaUnavailable
from research_tracker.pdf_intake import PdfRejected, check_upload
from research_tracker.timing import configuration_of
from research_tracker.models import TimingRecord
from research_tracker.storage.rules import clean_filename, clean_question
from research_tracker.web.security import check_post_request, check_upload_request
from research_tracker.web.views import build_page_context

log = logging.getLogger(__name__)


def build_routes(
    application, store, runner, processor, client, settings, templates, ollama_check
):
    router = APIRouter()

    @router.get("/")
    async def root(request: Request):
        tracker = store.get_tracker()
        if tracker is None:
            return templates.TemplateResponse(
                request=request,
                name="create_tracker.html",
                context={},
            )
        view = store.tracker_view(tracker.tracker_id)
        context = build_page_context(store, view, runner.status())
        context["tracker"] = tracker
        context["settings"] = settings
        return templates.TemplateResponse(
            request=request,
            name="tracker.html",
            context=context,
        )

    @router.post("/trackers")
    async def create_tracker(request: Request, question: str = Form(...)):
        if not check_post_request(request):
            raise HTTPException(
                403, "This request did not come from the Research Tracker page."
            )
        question = clean_question(question)
        if not question:
            raise HTTPException(400, "Enter a research question.")
        if len(question) > 500:
            raise HTTPException(400, "Keep the question under 500 characters.")
        try:
            store.create_tracker(question)
        except ValueError:
            raise HTTPException(409, "A tracker already exists.") from None
        return RedirectResponse("/", status_code=303)

    @router.post("/api/trackers/{tracker_id}/papers")
    def upload_paper(
        request: Request,
        tracker_id: int,
        file: UploadFile | None = File(None),
    ):
        if not check_upload_request(request):
            raise HTTPException(
                403, "Uploads must be sent from the Research Tracker page."
            )
        if store.get_tracker_by_id(tracker_id) is None:
            raise HTTPException(404, "This tracker does not exist.")
        if runner.is_busy():
            raise HTTPException(409, "Wait until the current paper finishes.")
        if file is None:
            raise HTTPException(400, "Choose a PDF file to upload.")
        data = file.file.read(settings.max_upload_bytes + 1)
        if len(data) > settings.max_upload_bytes:
            raise HTTPException(413, "Upload a PDF no larger than 25 MiB.")
        filename = clean_filename(file.filename or "")
        start = time.perf_counter()
        try:
            extracted = check_upload(data, filename, store, tracker_id, settings)
        except PdfRejected as error:
            raise HTTPException(error.status, error.message) from None
        elapsed = time.perf_counter() - start
        try:
            ollama_check()
        except OllamaUnavailable as error:
            raise HTTPException(503, str(error)) from None
        store.append_timing(
            TimingRecord(
                step="extracting",
                elapsed_seconds=elapsed,
                model_name=settings.model_name,
                configuration=configuration_of(settings),
                paper_label=filename,
            )
        )
        try:
            runner.submit(tracker_id, extracted)
        except Busy as error:
            raise HTTPException(409, str(error)) from None
        return JSONResponse(runner.status().model_dump(), status_code=202)

    @router.get("/api/trackers/{tracker_id}/status")
    async def status(tracker_id: int):
        if store.get_tracker_by_id(tracker_id) is None:
            raise HTTPException(404, "This tracker does not exist.")
        return runner.status()

    @router.get("/papers/{paper_id}/pdf")
    async def paper_pdf(paper_id: int):
        path = store.pdf_path(paper_id)
        if path is None:
            raise HTTPException(404, "Not found.")
        return FileResponse(
            path,
            media_type="application/pdf",
            filename=path.name,
            content_disposition_type="inline",
        )

    @router.get("/trackers/{tracker_id}/export")
    async def export_tracker(tracker_id: int):
        if store.get_tracker_by_id(tracker_id) is None:
            raise HTTPException(404, "This tracker does not exist.")
        try:
            path = store.write_tracker_md(tracker_id)
            data = path.read_bytes()
        except Exception:
            log.warning("could not regenerate tracker.md", exc_info=True)
            path = settings.data_dir / "tracker.md"
            if not path.is_file():
                raise HTTPException(
                    503, "The summary could not be exported. Try again."
                ) from None
            data = path.read_bytes()
        from fastapi.responses import Response

        return Response(
            data,
            media_type="text/markdown",
            headers={"Content-Disposition": 'attachment; filename="tracker.md"'},
        )

    @router.post("/notices/{notice_id}/dismiss")
    async def dismiss_notice(request: Request, notice_id: int):
        if not check_post_request(request):
            raise HTTPException(
                403, "This request did not come from the Research Tracker page."
            )
        store.dismiss_notice(notice_id)
        return RedirectResponse("/", status_code=303)

    application.include_router(router)
