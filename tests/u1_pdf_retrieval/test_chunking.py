from hypothesis import given

from research_tracker.indexer import chunk_pages
from research_tracker.models import Chunk
from research_tracker.settings import load_settings
from tests.u1_pdf_retrieval.strategies import pages


@given(pages)
def test_source_properties(source):
    config = load_settings(env_file=None)
    first = chunk_pages(source, config)
    assert first == chunk_pages(source, config)
    assert len({chunk.chunk_id for chunk in first}) == len(first)
    for chunk in first:
        page = source[chunk.pdf_page - 1]
        assert page[chunk.start_offset : chunk.end_offset] == chunk.text
        assert len(chunk.text.encode("utf-8")) <= config.chunk_bytes
        assert Chunk.model_validate_json(chunk.model_dump_json()) == chunk
    for page_number, text in enumerate(source, start=1):
        selected = []
        for chunk in first:
            if chunk.pdf_page == page_number:
                selected.append(chunk)
        if not text.strip():
            assert not selected
            continue
        assert selected[0].start_offset == 0
        end = 0
        previous_start = -1
        for chunk in selected:
            assert previous_start < chunk.start_offset <= end
            assert chunk.end_offset > end
            previous_start = chunk.start_offset
            end = chunk.end_offset
        assert end == len(text)


def test_unicode_offsets(config):
    text = "研究🙂" * 500
    chunks = chunk_pages(["", text], config)
    assert chunks[0].pdf_page == 2
    assert chunks[-1].end_offset == len(text)
    assert chunks[1].start_offset == chunks[0].end_offset - 40
