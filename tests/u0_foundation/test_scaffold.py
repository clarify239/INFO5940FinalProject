from fastapi.testclient import TestClient
from research_tracker.main import create_app, get_model_client
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.settings import load_settings


def test_page_loads_without_model_calls(tmp_path):
    fake = FakeModelClient()
    app = create_app(load_settings({"data_dir": tmp_path}, env_file=None), fake)
    with TestClient(app, base_url="http://127.0.0.1") as client:
        response = client.get("/")
        assert response.status_code == 200
        assert "Create a research tracker" in response.text
        assert get_model_client(app) is fake
        assert not fake.calls
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404
    assert (tmp_path / "tracker.sqlite3").is_file()


def test_page_escapes_configuration():
    app = create_app(
        load_settings({"data_dir": "/tmp/research-tracker-escape"}, env_file=None)
    )
    with TestClient(app, base_url="http://127.0.0.1") as client:
        html = client.get("/").text
        assert "<script>" not in html
