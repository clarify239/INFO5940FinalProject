from fastapi.testclient import TestClient
from research_tracker.main import create_app
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.settings import load_settings
from tests.u5_interface_persistence.support import make_draft


def test_empty_page_and_script_escape(tmp_path):
    settings = load_settings({"data_dir": tmp_path}, env_file=None)
    app = create_app(settings, FakeModelClient())
    with TestClient(app, base_url="http://127.0.0.1") as client:
        response = client.post(
            "/trackers",
            data={"question": "<script>alert(1)</script>"},
            headers={"sec-fetch-site": "same-origin"},
            follow_redirects=False,
        )
        assert response.status_code == 303
        page = client.get("/")
        assert page.status_code == 200
        assert "<script>alert" not in page.text
        assert "&lt;script&gt;" in page.text
        assert "Upload a PDF to start." in page.text
        assert "poll.js" in page.text


def test_committed_card_page(tmp_path):
    settings = load_settings({"data_dir": tmp_path}, env_file=None)
    from research_tracker.storage.store import TrackerStore
    from tests.u5_interface_persistence.support import MemoryIndex

    index = MemoryIndex()
    store = TrackerStore(settings, passage_index=index)
    tracker_id = store.create_tracker("Question")
    store.commit(tracker_id, make_draft(name="safe"))
    store.close()

    app = create_app(settings, FakeModelClient())
    with TestClient(app, base_url="http://127.0.0.1") as client:
        page = client.get("/")
        assert page.status_code == 200
        assert "safe" in page.text
        assert "Synthetic method" in page.text
        assert "Open PDF at page 1" in page.text
