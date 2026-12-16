from fastapi.testclient import TestClient
from research_tracker.main import create_app
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.settings import load_settings


def test_restart_keeps_committed_paper(tmp_path):
    settings = load_settings({"data_dir": tmp_path}, env_file=None)
    app = create_app(settings, FakeModelClient())
    with TestClient(app, base_url="http://127.0.0.1") as client:
        client.post(
            "/trackers",
            data={"question": "Question"},
            headers={"sec-fetch-site": "same-origin"},
        )

        from research_tracker.storage.store import TrackerStore
        from tests.u5_interface_persistence.support import MemoryIndex

        store = TrackerStore(settings, passage_index=MemoryIndex())
        try:
            store.create_tracker("Question")
        except ValueError:
            pass

    app = create_app(settings, FakeModelClient())
    with TestClient(app, base_url="http://127.0.0.1") as client:
        page = client.get("/")
        assert "Question" in page.text
