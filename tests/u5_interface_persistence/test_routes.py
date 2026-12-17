from fastapi.testclient import TestClient
from research_tracker.main import create_app
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.settings import load_settings


def test_create_and_page(tmp_path):
    settings = load_settings({"data_dir": tmp_path}, env_file=None)
    app = create_app(settings, FakeModelClient())
    with TestClient(app, base_url="http://127.0.0.1") as client:
        response = client.get("/")
        assert response.status_code == 200
        assert "Create a research tracker" in response.text

        response = client.post(
            "/trackers",
            data={"question": "How does sleep affect memory?"},
            headers={"sec-fetch-site": "same-origin"},
            follow_redirects=False,
        )
        assert response.status_code == 303

        response = client.get("/")
        assert response.status_code == 200
        assert "How does sleep affect memory?" in response.text
        assert "Upload a PDF to start." in response.text


def test_upload_missing_file_and_busy_order(tmp_path):
    settings = load_settings({"data_dir": tmp_path}, env_file=None)
    fake = FakeModelClient()
    app = create_app(settings, fake)
    with TestClient(app, base_url="http://127.0.0.1") as client:
        client.post(
            "/trackers",
            data={"question": "Question"},
            headers={"sec-fetch-site": "same-origin"},
        )
        response = client.post(
            "/api/trackers/1/papers",
            headers={"x-requested-with": "fetch"},
        )
        assert response.status_code == 400
        assert response.json()["error"] == "Choose a PDF file to upload."


def test_request_security(tmp_path):
    app = create_app(
        load_settings({"data_dir": tmp_path}, env_file=None),
        FakeModelClient(),
    )
    with TestClient(app, base_url="http://127.0.0.1") as client:
        response = client.post(
            "/trackers",
            data={"question": "Question"},
            headers={"sec-fetch-site": "cross-site"},
        )
        assert response.status_code == 403


# the rest of the error table in business-rules.md §8 and the routes in
# business-logic-model.md §7 and §8. each test uses the real store in a
# temporary folder, the fake model and a replaced Ollama check.

import pytest
from research_tracker.errors import Busy, OllamaUnavailable
from research_tracker.timing import TIMING_LOG_NAME
from tests.u5_interface_persistence.support import make_pdf

SAME_ORIGIN = {"sec-fetch-site": "same-origin"}
FETCH = {"x-requested-with": "fetch"}
NOT_PAGE = "This request did not come from the Research Tracker page."


def start(tmp_path, *, ollama_check=lambda: None, tracker=True):
    """an app with the fake model; returns (app, client) inside an entered TestClient."""
    settings = load_settings({"data_dir": tmp_path}, env_file=None)
    app = create_app(settings, FakeModelClient(), ollama_check=ollama_check)
    client = TestClient(app, base_url="http://127.0.0.1", raise_server_exceptions=False)
    client.__enter__()
    if tracker:
        created = client.post(
            "/trackers",
            data={"question": "Question"},
            headers=SAME_ORIGIN,
            follow_redirects=False,
        )
        assert created.status_code == 303
    return app, client


@pytest.fixture
def web(tmp_path):
    app, client = start(tmp_path)
    yield app, client
    client.__exit__(None, None, None)


def upload(client, data=None, *, tracker_id=1, headers=FETCH):
    return client.post(
        f"/api/trackers/{tracker_id}/papers",
        headers=headers,
        files={"file": ("paper.pdf", data or make_pdf("Paper One"), "application/pdf")},
    )


def page_message(response):
    """the message line of the HTML error page."""
    assert response.headers["content-type"].startswith("text/html")
    assert "Back to the tracker" in response.text
    return response.text


# host and request-origin checks


def test_host_must_be_loopback(web):
    _, client = web
    response = client.get("/", headers={"host": "evil.example"})
    assert response.status_code == 400
    assert response.text == "Invalid host header"
    assert client.get("/", headers={"host": "localhost:8000"}).status_code == 200
    assert client.get("/", headers={"host": "127.0.0.1:5940"}).status_code == 200


def test_upload_without_fetch_header_is_refused(web):
    app, client = web
    response = upload(client, headers={})
    assert response.status_code == 403
    assert response.json() == {
        "error": "Uploads must be sent from the Research Tracker page."
    }
    assert app.state.runner.status().state == "idle"


@pytest.mark.parametrize(
    "headers",
    [
        {"sec-fetch-site": "cross-site"},
        {"sec-fetch-site": "same-site"},
        {"origin": "http://evil.example"},
        {"origin": "http://127.0.0.1.evil.example"},
        {},
    ],
)
def test_other_posts_need_same_origin(tmp_path, headers):
    app, client = start(tmp_path, tracker=False)
    try:
        response = client.post("/trackers", data={"question": "Q"}, headers=headers)
        assert response.status_code == 403
        assert NOT_PAGE in page_message(response)
        assert app.state.store.get_tracker() is None
        response = client.post("/notices/1/dismiss", headers=headers)
        assert response.status_code == 403
        assert NOT_PAGE in page_message(response)
    finally:
        client.__exit__(None, None, None)


@pytest.mark.parametrize(
    "headers",
    [{"sec-fetch-site": "none"}, {"origin": "http://127.0.0.1"}],
)
def test_same_origin_alternatives_are_accepted(tmp_path, headers):
    _, client = start(tmp_path, tracker=False)
    try:
        response = client.post(
            "/trackers",
            data={"question": "Q"},
            headers=headers,
            follow_redirects=False,
        )
        assert response.status_code == 303
        assert response.headers["location"] == "/"
    finally:
        client.__exit__(None, None, None)


# POST /trackers


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"question": "   \t "}, "Enter a research question."),
        ({}, "Enter a research question."),
        ({"question": "x" * 501}, "Keep the question under 500 characters."),
    ],
)
def test_create_tracker_rejects_bad_questions(tmp_path, data, message):
    app, client = start(tmp_path, tracker=False)
    try:
        response = client.post("/trackers", data=data, headers=SAME_ORIGIN)
        assert response.status_code == 400
        assert message in page_message(response)
        assert app.state.store.get_tracker() is None
    finally:
        client.__exit__(None, None, None)


def test_question_of_exactly_500_characters_is_accepted(tmp_path):
    app, client = start(tmp_path, tracker=False)
    try:
        response = client.post(
            "/trackers",
            data={"question": "x" * 500},
            headers=SAME_ORIGIN,
            follow_redirects=False,
        )
        assert response.status_code == 303
        assert app.state.store.get_tracker().question == "x" * 500
    finally:
        client.__exit__(None, None, None)


def test_second_tracker_is_refused(web):
    app, client = web
    response = client.post("/trackers", data={"question": "Other"}, headers=SAME_ORIGIN)
    assert response.status_code == 409
    assert "A tracker already exists." in page_message(response)
    assert app.state.store.get_tracker().question == "Question"


# POST /api/trackers/{id}/papers


def test_upload_to_unknown_tracker(web):
    _, client = web
    response = upload(client, tracker_id=7)
    assert response.status_code == 404
    assert response.json() == {"error": "This tracker does not exist."}


def test_busy_runner_refuses_before_extraction(web, monkeypatch):
    app, client = web
    import research_tracker.web.routes as routes

    checked = []
    monkeypatch.setattr(app.state.runner, "is_busy", lambda: True)
    monkeypatch.setattr(routes, "check_upload", lambda *a, **k: checked.append(a))
    response = upload(client)
    assert response.status_code == 409
    assert response.json() == {"error": "Wait until the current paper finishes."}
    assert checked == []


def test_busy_from_submit_is_409(web, monkeypatch):
    app, client = web

    def refuse(*_):
        raise Busy("Wait until the current paper finishes.")

    monkeypatch.setattr(app.state.runner, "submit", refuse)
    response = upload(client)
    assert response.status_code == 409
    assert response.json() == {"error": "Wait until the current paper finishes."}


def test_rejected_pdf_answers_its_status_and_message(web):
    app, client = web
    response = upload(client, b"this is not a pdf")
    assert response.status_code == 400
    assert response.json() == {"error": "Upload a PDF file."}
    assert app.state.store.paper_count(1) == 0


def test_bad_pdf_is_reported_before_the_ollama_check(tmp_path):
    calls = []
    app, client = start(tmp_path, ollama_check=lambda: calls.append("check"))
    try:
        assert upload(client, b"not a pdf").status_code == 400
        assert calls == []
    finally:
        client.__exit__(None, None, None)


@pytest.mark.parametrize(
    "message",
    [
        "Cannot reach Ollama at http://localhost:11434. Start Ollama and try again.",
        "The model chat is not installed. Run: ollama create chat -f Modelfile",
    ],
)
def test_failed_ollama_check_is_503_and_saves_nothing(tmp_path, message):
    def fail():
        raise OllamaUnavailable(message)

    app, client = start(tmp_path, ollama_check=fail)
    try:
        response = upload(client)
        assert response.status_code == 503
        assert response.json() == {"error": message}
        assert app.state.store.paper_count(1) == 0
        assert app.state.store.list_notices(1) == []
        assert app.state.runner.status().state == "idle"
        assert not (tmp_path / TIMING_LOG_NAME).exists()
        assert list((tmp_path / "pdfs").glob("*.pdf")) == []
    finally:
        client.__exit__(None, None, None)


def test_accepted_upload_is_202_and_logs_extracting(web, monkeypatch):
    app, client = web
    submitted = []
    monkeypatch.setattr(
        app.state.runner, "submit", lambda tracker_id, pdf: submitted.append(pdf)
    )
    response = upload(client)
    assert response.status_code == 202
    assert set(response.json()) >= {"state", "step", "original_filename", "error"}
    assert [pdf.original_filename for pdf in submitted] == ["paper.pdf"]
    log = (tmp_path_of(app) / TIMING_LOG_NAME).read_text(encoding="utf-8")
    assert '"extracting"' in log
    assert "paper.pdf" in log


def tmp_path_of(app):
    return app.state.settings.data_dir


# GET /api/trackers/{id}/status


def test_status_json(web):
    _, client = web
    response = client.get("/api/trackers/1/status")
    assert response.status_code == 200
    assert response.json()["state"] == "idle"
    response = client.get("/api/trackers/2/status")
    assert response.status_code == 404
    assert response.json() == {"error": "This tracker does not exist."}


# GET /papers/{id}/pdf


@pytest.mark.parametrize("path", ["/papers/9/pdf", "/papers/abc/pdf", "/papers/-1/pdf"])
def test_unknown_or_bad_paper_id_is_not_found(web, path):
    _, client = web
    response = client.get(path)
    assert response.status_code == 404
    assert "Not found." in page_message(response)


# unknown routes


def test_unknown_route_is_not_found(web):
    _, client = web
    response = client.get("/no-such-page")
    assert response.status_code == 404
    assert "Not found." in page_message(response)
    response = client.get("/api/no-such-route")
    assert response.status_code == 404
    assert response.json() == {"error": "Not found."}


# GET /trackers/{id}/export


def test_export_is_a_tracker_md_attachment(web):
    app, client = web
    response = client.get("/trackers/1/export")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")
    assert (
        response.headers["content-disposition"] == 'attachment; filename="tracker.md"'
    )
    assert response.content == (tmp_path_of(app) / "tracker.md").read_bytes()
    response = client.get("/trackers/2/export")
    assert response.status_code == 404
    assert "This tracker does not exist." in page_message(response)


def test_export_falls_back_to_the_last_saved_file(web, monkeypatch):
    app, client = web
    (tmp_path_of(app) / "tracker.md").write_text("# earlier export\n", encoding="utf-8")

    def broken(_):
        raise OSError("disk full")

    monkeypatch.setattr(app.state.store, "write_tracker_md", broken)
    response = client.get("/trackers/1/export")
    assert response.status_code == 200
    assert response.text == "# earlier export\n"


def test_export_without_any_file_is_503(web, monkeypatch):
    app, client = web
    (tmp_path_of(app) / "tracker.md").unlink(missing_ok=True)

    def broken(_):
        raise OSError("disk full")

    monkeypatch.setattr(app.state.store, "write_tracker_md", broken)
    response = client.get("/trackers/1/export")
    assert response.status_code == 503
    assert "The summary could not be exported. Try again." in page_message(response)


# POST /notices/{id}/dismiss


def test_dismiss_always_redirects(web):
    app, client = web
    job = app.state.store.start_job(1, "a" * 64, "Left.pdf")
    app.state.store.cleanup_uncommitted()
    assert [n.notice_id for n in app.state.store.list_notices(1)] == [job]
    for _ in range(2):
        response = client.post(
            f"/notices/{job}/dismiss", headers=SAME_ORIGIN, follow_redirects=False
        )
        assert response.status_code == 303
        assert response.headers["location"] == "/"
    assert app.state.store.list_notices(1) == []
    response = client.post(
        "/notices/999/dismiss", headers=SAME_ORIGIN, follow_redirects=False
    )
    assert response.status_code == 303


# any other error


def test_unexpected_error_is_500_without_details(web, monkeypatch, caplog):
    app, client = web

    def explode(*_):
        raise RuntimeError("secret paper text")

    monkeypatch.setattr(app.state.store, "get_tracker", explode)
    response = client.get("/")
    assert response.status_code == 500
    text = page_message(response)
    assert "Something went wrong. Check the terminal for details." in text
    assert "secret paper text" not in text
    assert "Traceback" not in text
    assert "secret paper text" in caplog.text

    monkeypatch.setattr(app.state.runner, "status", explode)
    response = client.get("/api/trackers/1/status")
    assert response.status_code == 500
    assert response.json() == {
        "error": "Something went wrong. Check the terminal for details."
    }
