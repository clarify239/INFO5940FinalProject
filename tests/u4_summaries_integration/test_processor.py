import pytest
from research_tracker.errors import ProcessingFailed
from research_tracker.model_client.base import ModelReply
from research_tracker.processor import MESSAGES, STOPPED, Processor
from tests.u4_summaries_integration.support import (
    OVERVIEW,
    SUMMARY,
    ScriptedClient,
    extracted,
    new_store,
    script,
    settings,
    step_names,
    text,
)

BAD = ModelReply(content="this is not json")
BAD_TEXT = ModelReply(content="# A heading is not allowed")


@pytest.fixture
def store(tmp_path):
    return new_store(tmp_path)


def run(store, steps, name="a.pdf", fail_embeds=0, **hooks):
    client = ScriptedClient(steps, fail_embeds=fail_embeds)
    processor = Processor(store, client, settings())
    return processor, client, extracted(name)


def seed_first_paper(store):
    processor, client, paper = run(store, script("new_angle", first=True))
    return processor.process(1, paper)


def test_first_paper_runs_every_step_in_order(store):
    processor, client, paper = run(store, script("new_angle", first=True))
    progress = []
    record = processor.process(1, paper, on_progress=progress.append)
    assert progress == ["indexing", "writing_card", "comparing", "updating_tracker"]
    assert step_names(client) == [
        "card_metadata",
        "card_notes",
        "card_synthesis",
        "comparing",
        "section_summary",
        "overview",
    ]
    assert record.display_name == "Learning With Notes"
    assert record.primary_section_id == 1
    sections = store.list_sections(1)
    assert [(s.name, s.summary) for s in sections] == [("Lab memory studies", SUMMARY)]
    assert store.get_tracker().overview == OVERVIEW
    assert store.exports == 1 and (store.folder / "tracker.md").exists()


def test_each_background_step_is_timed_once_with_the_filename(store):
    processor, client, paper = run(store, script("new_angle", first=True))
    processor.process(1, paper)
    assert [r.step for r in store.timings] == [
        "indexing",
        "writing_card",
        "comparing",
        "updating_tracker",
    ]
    for record in store.timings:
        assert record.paper_label == "a.pdf" and record.elapsed_seconds >= 0
        assert record.configuration["thinking"] is False


def test_adds_to_compares_with_the_saved_paper(store):
    seed_first_paper(store)
    processor, client, paper = run(
        store, script("adds_to", title="Second Paper"), name="b.pdf"
    )
    record = processor.process(1, paper)
    assert record.classification.kind == "adds_to"
    assert record.primary_section_id == 1
    assert step_names(client).count("section_summary") == 1


def test_redundant_and_not_relevant_skip_both_rewrites(store):
    seed_first_paper(store)
    before = store.get_tracker().overview
    for kind, name in (("redundant", "b.pdf"), ("not_relevant", "c.pdf")):
        processor, client, paper = run(store, script(kind, title=name), name=name)
        processor.process(1, paper)
        assert "section_summary" not in step_names(client)
        assert "overview" not in step_names(client)
    assert store.get_tracker().overview == before
    assert store.list_sections(1)[0].summary == SUMMARY
    assert store.paper_count(1) == 3


def test_progress_detail_reports_card_batches_and_clears(store):
    processor, client, paper = run(store, script("new_angle", first=True))
    details = []
    processor.process(1, paper, on_detail=details.append)
    assert "card batch 1 of 1" in details
    assert details[0] == "" and details[-1] == ""
    assert details.count("") == 4


@pytest.mark.parametrize("failures", [1, 2])
def test_indexing_is_retried_up_to_two_more_times(store, failures):
    processor, client, paper = run(
        store, script("new_angle", first=True), fail_embeds=failures
    )
    record = processor.process(1, paper)
    assert record.paper_id == 1
    assert len([r for r in store.timings if r.step == "indexing"]) == 1


def test_indexing_gives_up_after_three_attempts(store):
    before = store.snapshot()
    processor, client, paper = run(
        store, script("new_angle", first=True), fail_embeds=3
    )
    with pytest.raises(ProcessingFailed) as caught:
        processor.process(1, paper)
    assert caught.value.step == "indexing"
    assert caught.value.message == MESSAGES["indexing"]
    assert store.snapshot() == before and store.commits == 0
    assert client.fail_embeds == 0
    assert [r.step for r in store.timings] == ["indexing"]


def test_card_step_is_retried_and_then_fails(store):
    steps = script("new_angle", first=True)
    steps["card_metadata"] = [BAD, BAD] + steps["card_metadata"]
    processor, client, paper = run(store, steps)
    assert processor.process(1, paper).paper_id == 1
    assert step_names(client).count("card_metadata") == 3

    other = new_store(store.folder)
    steps = script("new_angle", first=True)
    steps["card_metadata"] = [BAD, BAD, BAD]
    processor, client, paper = run(other, steps)
    with pytest.raises(ProcessingFailed) as caught:
        processor.process(1, paper)
    assert caught.value.step == "writing_card"
    assert caught.value.message == MESSAGES["writing_card"]
    assert other.commits == 0


def test_comparing_is_never_rerun_by_the_processor(store):
    steps = script("new_angle", first=True)
    steps["comparing"] = [BAD, BAD, BAD, BAD, BAD, BAD, BAD, BAD, BAD]
    processor, client, paper = run(store, steps)
    before = store.snapshot()
    with pytest.raises(ProcessingFailed) as caught:
        processor.process(1, paper)
    assert caught.value.step == "comparing"
    # the first-paper call makes its own three attempts and nothing more.
    assert step_names(client).count("comparing") == 3
    assert step_names(client).count("card_metadata") == 1
    assert caught.value.message.endswith("uploading it again.")
    assert store.snapshot() == before and store.commits == 0


def test_update_step_reuses_a_good_summary_when_it_is_rerun(store):
    steps = script("new_angle", first=True)
    steps["overview"] = [BAD_TEXT, BAD_TEXT, text(OVERVIEW)]
    processor, client, paper = run(store, steps)
    processor.process(1, paper)
    assert step_names(client).count("section_summary") == 1
    assert step_names(client).count("overview") == 3


def test_update_step_gives_up_after_three_attempts(store):
    steps = script("new_angle", first=True)
    steps["overview"] = [BAD_TEXT, BAD_TEXT, BAD_TEXT]
    processor, client, paper = run(store, steps)
    with pytest.raises(ProcessingFailed) as caught:
        processor.process(1, paper)
    assert caught.value.step == "updating_tracker"
    assert caught.value.message == MESSAGES["updating_tracker"]
    assert store.commits == 0


def test_a_failed_commit_is_not_retried_and_leaves_nothing(store):
    store.fail_before_commit = True
    before = store.snapshot()
    processor, client, paper = run(store, script("new_angle", first=True))
    with pytest.raises(ProcessingFailed) as caught:
        processor.process(1, paper)
    assert caught.value.step == "saving"
    assert caught.value.message == MESSAGES["saving"]
    assert store.commits == 1 and store.snapshot() == before
    assert store.exports == 0


def test_a_failed_export_keeps_the_paper(store):
    store.fail_export = True
    processor, client, paper = run(store, script("new_angle", first=True))
    record = processor.process(1, paper)
    assert record.paper_id == 1 and store.paper_count(1) == 1


def test_every_failure_message_is_fixed_and_says_to_upload_again():
    for step, message in MESSAGES.items():
        assert "Upload it again to retry." in message
    assert "Upload it again to retry." in STOPPED


def test_a_stop_request_ends_the_paper_before_the_next_step(store):
    processor, client, paper = run(store, script("new_angle", first=True))
    calls = []

    def stop():
        calls.append(1)
        return len(calls) > 2

    with pytest.raises(ProcessingFailed) as caught:
        processor.process(1, paper, should_stop=stop)
    assert caught.value.message == STOPPED
    assert caught.value.step == "comparing"
    assert store.commits == 0
    assert "comparing" not in step_names(client)


def test_a_stop_request_before_saving(store):
    processor, client, paper = run(store, script("new_angle", first=True))
    calls = []

    def stop():
        calls.append(1)
        return len(calls) > 4

    with pytest.raises(ProcessingFailed) as caught:
        processor.process(1, paper, should_stop=stop)
    assert caught.value.step == "saving" and store.commits == 0


def test_unknown_tracker_is_a_bug_not_a_failed_paper(store):
    processor, client, paper = run(store, script("new_angle", first=True))
    with pytest.raises(ValueError):
        processor.process(9, paper)
