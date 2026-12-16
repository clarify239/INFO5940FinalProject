from fastapi import Request
from starlette.middleware.trustedhost import TrustedHostMiddleware


def host_middleware(application):
    application.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["127.0.0.1", "localhost"],
    )


def check_upload_request(request: Request) -> bool:
    return request.headers.get("x-requested-with") == "fetch"


def check_post_request(request: Request) -> bool:
    fetched = request.headers.get("sec-fetch-site")
    if fetched in {"same-origin", "none"}:
        return True
    origin = request.headers.get("origin")
    if origin:
        try:
            from urllib.parse import urlsplit

            parsed = urlsplit(origin)
            host = parsed.hostname
            if host == request.url.hostname:
                return True
        except (TypeError, ValueError):
            return False
    return False
