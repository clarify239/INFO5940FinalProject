from hypothesis import given, settings as hyp_settings
from hypothesis import strategies as st
from research_tracker.model_client.base import ModelReply
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.models import Classification, PassageRef
from research_tracker.settings import load_settings
from research_tracker.tracker_updater import plan_update
from tests.u3_comparison.conftest import QUESTION, build_store, make_card

REF = PassageRef(paper_id="NEW", chunk_id="p1-c1", pdf_page=1)
SETTINGS = load_settings(env_file=None)
EMBEDDER = FakeModelClient()


def label_for(kind, section_id):
    if kind == "new_angle":
        fields = {"new_section_name": "A broad new name"}
    elif kind == "adds_to":
        fields = {"section_id": section_id, "relationship": "extends"}
    elif kind == "redundant":
        fields = {"section_id": 1, "redundant_with_paper_id": 1}
    else:
        fields = {}
    return Classification(kind=kind, reason="A reason.", citations=[REF], **fields)


@hyp_settings(max_examples=60, deadline=None)
@given(
    st.sampled_from(["new_angle", "adds_to", "redundant", "not_relevant"]),
    st.sampled_from([1, 2]),
    st.booleans(),
)
def test_update_invariants(kind, section_id, has_findings):
    store = build_store(EMBEDDER)
    before = {s.section_id: s.name for s in store.list_sections(1)}
    client = FakeModelClient(
        {
            "section_summary": [ModelReply(content="A short summary.")],
            "overview": [ModelReply(content="A short overview.")],
        }
    )
    card = make_card("Any paper", [REF], findings=has_findings)
    update = plan_update(
        label_for(kind, section_id), card, QUESTION, store, client, SETTINGS
    )
    assert not (update.new_section and update.updated_section_id)
    assert update.citations == []
    after = {s.section_id: s.name for s in store.list_sections(1)}
    assert after == before
    if kind in ("redundant", "not_relevant"):
        assert client.calls == ()
    else:
        assert len(client.calls) == 2
    if kind == "new_angle":
        assert update.new_section == "A broad new name"
    if kind == "adds_to":
        assert update.updated_section_id == section_id
