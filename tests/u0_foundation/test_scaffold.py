from fastapi.testclient import TestClient
from research_tracker.main import create_app, get_model_client
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.settings import load_settings


def test_page_loads_without_model_calls(tmp_path):
    fake = FakeModelClient()
    app = create_app(load_settings({"data_dir": tmp_path}, env_file=None), fake)
    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 200
        assert "not implemented yet" in response.text
        assert get_model_client(app) is fake
        assert not fake.calls
        assert client.post("/api/trackers/1/papers").status_code == 404
        assert client.post("/trackers").status_code == 404
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404
    assert not list(tmp_path.iterdir())


def test_page_escapes_configuration():
    app = create_app(
        load_settings({"model_name": "<script>alert(1)</script>"}, env_file=None)
    )
    with TestClient(app) as client:
        html = client.get("/").text
        from html import escape

        assert "<script>" not in html and escape("<script>") in html
        assert app.state.model_client is None
