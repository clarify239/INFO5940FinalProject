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
