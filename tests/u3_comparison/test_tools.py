import pytest
from research_tracker.agent.tools import ToolBox
from research_tracker.errors import InvalidToolCall
from research_tracker.model_client.fake import FakeModelClient


@pytest.fixture
def client():
    return FakeModelClient()


@pytest.fixture
def toolbox(store, new_passages, client, settings):
    return ToolBox(store, new_passages, client, settings, 1)


def embeddings(client):
    count = 0
    for call in client.calls:
        if call["step"] == "embedding":
            count += 1
    return count


def test_specs_name_three_tools(toolbox):
    names = [spec.name for spec in toolbox.specs]
    assert names == ["search_passages", "read_card", "list_sections"]


def test_saved_search_fields_and_seen(toolbox):
    results = toolbox.call("search_passages", '{"query": "note review", "k": 3}')
    assert 1 <= len(results) <= 3
    for item in results:
        assert set(item) == {"paper_id", "display_name", "chunk_id", "pdf_page", "text"}
        assert item["paper_id"] in {1, 2, 3}
        assert (item["paper_id"], item["chunk_id"]) in toolbox.seen
    assert len(toolbox.retrieved) == len(results)


def test_saved_search_never_returns_not_relevant_paper(toolbox):
    for query in ("compost tomato yields", "garden plots seasons", "notes"):
        results = toolbox.call("search_passages", {"query": query})
        assert all(item["paper_id"] != 4 for item in results)


def test_new_scope_searches_only_the_new_paper(toolbox):
    results = toolbox.call("search_passages", {"query": "experiment", "scope": "new"})
    assert results and all(item["paper_id"] == "NEW" for item in results)


def test_search_text_is_cut(store, new_chunks, client, settings):
    from research_tracker.indexer import InMemoryPassages

    long_chunk = new_chunks[0].model_copy(
        update={"text": "word " * 200, "end_offset": 1000}
    )
    passages = InMemoryPassages([long_chunk], client.embed(["x"]))
    toolbox = ToolBox(store, passages, client, settings, 1)
    result = toolbox.call("search_passages", {"query": "word", "scope": "new"})
    assert len(result[0]["text"]) <= 600 and result[0]["text"].endswith("\u2026")


def test_read_card_fields_and_seen(toolbox):
    result = toolbox.call("read_card", {"paper_id": 1})
    assert set(result) == {
        "paper_id",
        "display_name",
        "section",
        "title",
        "authors",
        "year",
        "findings",
        "methods",
        "limitations",
        "no_findings_reason",
    }
    assert "quotes" not in result
    assert result["section"] == "Note review timing"
    assert (1, "p1-c1") in toolbox.seen
    assert toolbox.retrieved == []


def test_list_sections(toolbox):
    result = toolbox.call("list_sections", "{}")
    assert result == [
        {
            "section_id": 1,
            "name": "Note review timing",
            "summary": "",
            "paper_count": 2,
        },
        {
            "section_id": 2,
            "name": "Lecture attendance",
            "summary": "",
            "paper_count": 1,
        },
    ]
    assert toolbox.call("list_sections", "") == result


@pytest.mark.parametrize(
    "name, arguments, message",
    [
        ("delete_paper", "{}", "unknown tool name"),
        ("search_passages", "not json", "arguments must be a JSON object"),
        ("search_passages", "[1, 2]", "arguments must be a JSON object"),
        ("search_passages", {"query": "x", "limit": 2}, "unknown argument limit"),
        ("search_passages", {"query": "   "}, "query must be 1 to 300 characters"),
        ("search_passages", {"query": "x" * 301}, "query must be 1 to 300 characters"),
        ("search_passages", {"query": 5}, "query must be 1 to 300 characters"),
        (
            "search_passages",
            {"query": "x", "scope": "all"},
            "scope must be saved or new",
        ),
        ("search_passages", {"query": "x", "k": 0}, "k must be a whole number"),
        ("search_passages", {"query": "x", "k": 4}, "k must be a whole number"),
        ("search_passages", {"query": "x", "k": True}, "k must be a whole number"),
        ("read_card", {"paper_id": 4}, "paper_id must be a saved paper"),
        ("read_card", {"paper_id": "1"}, "paper_id must be a saved paper"),
        ("read_card", {}, "paper_id must be a saved paper"),
        ("list_sections", {"all": True}, "unknown argument all"),
    ],
)
def test_bad_calls_run_nothing(toolbox, client, name, arguments, message):
    with pytest.raises(InvalidToolCall) as error:
        toolbox.call(name, arguments)
    assert message in str(error.value)
    assert embeddings(client) == 0
    assert toolbox.seen == {} and toolbox.retrieved == []
