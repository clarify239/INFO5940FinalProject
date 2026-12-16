import json
from pathlib import Path
import pytest
from research_tracker.model_client.fake import FakeModelClient
from tests.fakes.fake_store import FakeTrackerStore


@pytest.fixture
def pages():
    return json.loads((Path(__file__).parent / "fixtures" / "pages.json").read_text())


@pytest.fixture
def fake_client():
    return FakeModelClient()


@pytest.fixture(params=["fake", "real"])
def store_kind(request):
    return request.param


@pytest.fixture
def store_factory(store_kind, tmp_path_factory):
    """every contract test runs against the fake store and the real one (q19)."""
    if store_kind == "fake":
        yield FakeTrackerStore
        return
    from research_tracker.settings import load_settings
    from research_tracker.storage.store import TrackerStore

    opened = []

    def build():
        folder = tmp_path_factory.mktemp("store") / "data"
        store = TrackerStore(load_settings({"data_dir": folder}, env_file=None))
        opened.append(store)
        return store

    yield build
    for store in opened:
        store.close()


@pytest.fixture
def break_next_commit():
    """make the next commit of a store fail after its checks, whichever store it is."""

    def arrange(store):
        if isinstance(store, FakeTrackerStore):
            original = store.commit

            def failing(tracker_id, draft):
                store.fail_before_commit = True
                try:
                    return original(tracker_id, draft)
                finally:
                    store.fail_before_commit = False
                    store.commit = original

            store.commit = failing
            return
        original = store._save_rows

        def failing_rows(*args):
            # the pdf and the index entries are already written at this point.
            store._save_rows = original
            raise RuntimeError("injected failure before the final transaction")

        store._save_rows = failing_rows

    return arrange


@pytest.fixture
def draft_factory(pages):
    from tests.u5_interface_persistence.support import make_draft

    def build(name="one", kind="new_angle", section_id=None, target=None):
        return make_draft(pages, name, kind, section_id, target)

    return build
