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


@pytest.fixture
def store_factory():
    return FakeTrackerStore


@pytest.fixture
def draft_factory(pages):
    from tests.u5_interface_persistence.support import make_draft

    def build(name="one", kind="new_angle", section_id=None, target=None):
        return make_draft(pages, name, kind, section_id, target)

    return build
