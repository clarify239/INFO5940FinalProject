import math
import pytest

from research_tracker.indexer import chunk_pages, embed_chunks, embed_text
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.errors import ModelError


class BatchClient:
    def __init__(self, fail=False, mismatch=False):
        self.calls = []
        self.fail = fail
        self.mismatch = mismatch

    def embed(self, texts):
        self.calls.append(list(texts))
        if self.fail and len(self.calls) == 2:
            raise ModelError("synthetic failure")
        dimension = 3 if self.mismatch and len(self.calls) == 2 else 2
        vectors = []
        for text in texts:
            vectors.append([float(len(text))] * dimension)
        return vectors


def test_batch_order(config):
    chunks = chunk_pages(["source " * 3000], config)
    client = BatchClient()
    vectors = embed_chunks(chunks, client, config)
    flattened = []
    for batch in client.calls:
        assert len(batch) <= 8
        flattened.extend(batch)
    assert flattened == [chunk.text for chunk in chunks]
    assert len(vectors) == len(chunks)


@pytest.mark.parametrize("fail,mismatch", [(True, False), (False, True)])
def test_later_batch_fails(config, fail, mismatch):
    chunks = chunk_pages(["source " * 3000], config)
    with pytest.raises((ModelError, ValueError)):
        embed_chunks(chunks, BatchClient(fail, mismatch), config)


def test_empty_chunks_skip_model(config):
    client = BatchClient()
    assert embed_chunks([], client, config) == []
    assert not client.calls


def test_long_text_keeps_tail(config):
    text = "研究🙂" * 1000 + "FINAL EVIDENCE"
    client = BatchClient()
    vector = embed_text(text, client, config)
    spans = []
    for batch in client.calls:
        spans.extend(batch)
    assert "".join(spans) == text
    assert all(len(span.encode("utf-8")) <= 1200 for span in spans)
    assert math.isclose(math.hypot(*vector), 1)


def test_empty_embedding_text(config):
    with pytest.raises(ValueError):
        embed_text("   ", FakeModelClient(), config)
