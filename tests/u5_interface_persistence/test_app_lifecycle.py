from fastapi.testclient import TestClient
from research_tracker.main import create_app
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.settings import load_settings


from research_tracker.storage.store import TrackerStore
from tests.u5_interface_persistence.support import MemoryIndex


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


# start-up and shutdown (business-logic-model.md §6, business-rules.md §6)

import logging
import sqlite3

import pytest

import research_tracker.main as main
from research_tracker.errors import SchemaMismatch
from research_tracker.jobs import ThreadedJobRunner


def recorded(monkeypatch, cls, name, log, label=None):
    """wrap cls.name so each call appends its label to log before running."""
    original = getattr(cls, name)

    def wrapper(self, *args, **kwargs):
        log.append(label or name)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(cls, name, wrapper)


def test_start_up_and_shutdown_order(tmp_path, monkeypatch):
    settings = load_settings({"data_dir": tmp_path}, env_file=None)
    seed = TrackerStore(settings)
    seed.create_tracker("Question")
    seed.close()

    log = []
    recorded(monkeypatch, TrackerStore, "__init__", log, "open store")
    recorded(monkeypatch, TrackerStore, "cleanup_uncommitted", log, "cleanup")
    recorded(monkeypatch, TrackerStore, "write_tracker_md", log, "tracker.md")
    recorded(monkeypatch, ThreadedJobRunner, "start", log, "runner start")
    recorded(monkeypatch, ThreadedJobRunner, "stop", log, "runner stop")
    recorded(monkeypatch, TrackerStore, "close", log, "store close")
    stop_timeouts = []
    original_stop = ThreadedJobRunner.stop

    def stop(self, timeout=None):
        stop_timeouts.append(timeout)
        return original_stop(self, timeout=timeout)

    monkeypatch.setattr(ThreadedJobRunner, "stop", stop)

    app = create_app(settings, FakeModelClient(), ollama_check=lambda: None)
    with TestClient(app, base_url="http://127.0.0.1"):
        assert log == ["open store", "cleanup", "tracker.md", "runner start"]
    assert log[4:] == ["runner stop", "store close"]
    assert stop_timeouts == [5]


def test_schema_mismatch_stops_start_up(tmp_path):
    connection = sqlite3.connect(tmp_path / "tracker.sqlite3")
    connection.execute("PRAGMA user_version = 2")
    connection.close()
    settings = load_settings({"data_dir": tmp_path}, env_file=None)
    app = create_app(settings, FakeModelClient(), ollama_check=lambda: None)
    with pytest.raises(SchemaMismatch) as caught:
        with TestClient(app, base_url="http://127.0.0.1"):
            pass
    assert str(caught.value) == (
        "Data folder uses an older format; delete data/ to start over."
    )


def test_start_up_cleans_leftovers_and_shows_notices(tmp_path):
    settings = load_settings({"data_dir": tmp_path}, env_file=None)
    seed = TrackerStore(settings, passage_index=MemoryIndex())
    tracker_id = seed.create_tracker("Question")
    seed.start_job(tracker_id, "b" * 64, "Unfinished.pdf")
    seed.close()
    leftover = tmp_path / "tracker.md.abc123.tmp"
    leftover.write_text("half written", encoding="utf-8")

    app = create_app(settings, FakeModelClient(), ollama_check=lambda: None)
    with TestClient(app, base_url="http://127.0.0.1") as client:
        assert not leftover.exists()
        assert (tmp_path / "tracker.md").is_file()
        page = client.get("/").text
        assert "Unfinished.pdf was still processing when the app closed" in page
        assert "Dismiss" in page


def test_failed_tracker_md_at_start_up_is_logged_and_app_starts(
    tmp_path, monkeypatch, caplog
):
    settings = load_settings({"data_dir": tmp_path}, env_file=None)
    seed = TrackerStore(settings)
    seed.create_tracker("Question")
    seed.close()

    def broken(self, tracker_id):
        raise OSError("disk full")

    monkeypatch.setattr(TrackerStore, "write_tracker_md", broken)
    app = create_app(settings, FakeModelClient(), ollama_check=lambda: None)
    with caplog.at_level(logging.WARNING, logger=main.__name__):
        with TestClient(app, base_url="http://127.0.0.1") as client:
            assert client.get("/").status_code == 200
    assert "tracker.md could not be regenerated at startup" in caplog.text


def test_start_up_stays_in_the_data_folder_and_makes_no_model_calls(
    tmp_path, monkeypatch
):
    # replaces "no files created before a tracker exists" (Step 5 plan
    # correction): the store opens at start-up, so the data folder is created,
    # but nothing may be written anywhere else and no model call is made.
    data = tmp_path / "data"
    working = tmp_path / "working"
    working.mkdir()
    monkeypatch.chdir(working)
    fake = FakeModelClient()
    readiness = []
    app = create_app(
        load_settings({"data_dir": data}, env_file=None),
        fake,
        ollama_check=lambda: readiness.append("checked"),
    )
    with TestClient(app, base_url="http://127.0.0.1") as client:
        assert client.get("/").status_code == 200
        assert client.get("/api/trackers/1/status").status_code == 404
    assert sorted(p.name for p in tmp_path.iterdir()) == ["data", "working"]
    assert list(working.iterdir()) == []
    assert (data / "tracker.sqlite3").is_file()
    assert not fake.calls
    assert readiness == []
