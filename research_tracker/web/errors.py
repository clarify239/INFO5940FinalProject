import logging
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger(__name__)

NOT_FOUND = "Not found."


def register_error_handlers(application: FastAPI, templates: Jinja2Templates) -> None:
    @application.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # a path value of the wrong type (for example /papers/abc/pdf) is a bad
        # path ID, which business-rules.md §8 answers with 404 "Not found."
        if any(error.get("loc", ())[:1] == ("path",) for error in exc.errors()):
            return respond(request, 404, NOT_FOUND)
        message = "Choose a PDF file to upload."
        if request.url.path == "/trackers":
            message = "Enter a research question."
        return respond(request, 400, message)

    # registered for Starlette's class so unknown routes (raised by the router,
    # not by FastAPI) get the same JSON or HTML answer as the routes' own errors
    @application.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        message = str(exc.detail)
        if exc.status_code == 404 and message == "Not Found":
            message = NOT_FOUND
        return respond(request, exc.status_code, message)

    @application.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        log.exception("unexpected web request error")
        return respond(
            request,
            500,
            "Something went wrong. Check the terminal for details.",
        )

    def respond(request: Request, status: int, message: str):
        if request.url.path.startswith("/api/"):
            return JSONResponse({"error": message}, status_code=status)
        return templates.TemplateResponse(
            request=request,
            name="error.html",
            context={"message": message},
            status_code=status,
        )
