import httpx
import pytest

from research_tracker.indexer import chunk_pages, embed_chunks, embed_text
from research_tracker.model_client.ollama import OllamaClient
from research_tracker.vectors import check_vector

pytestmark = pytest.mark.model


@pytest.mark.parametrize("text", ["Research evidence " * 140, "研究🙂" * 300])
def test_live_bounded_chunks(config, text):
    chunks = chunk_pages([text], config)
    client = OllamaClient(config)
    try:
        vectors = embed_chunks(chunks, client, config)
        assert len(vectors) == len(chunks)
        for vector in vectors:
            check_vector(vector, len(vectors[0]))
        vector = embed_text(text, client, config)
        check_vector(vector, len(vectors[0]))
        endpoint = config.ollama_base_url.removesuffix("/v1") + "/api/embed"
        response = httpx.post(
            endpoint,
            json={
                "model": config.embedding_model,
                "input": chunks[0].text,
                "truncate": False,
            },
            timeout=config.timeout_seconds,
            trust_env=False,
        )
        assert response.status_code == 200
        assert len(response.json()["embeddings"][0]) == len(vectors[0])
    finally:
        client.close()


def test_live_pdf_to_search(config, pdf_factory, tracker, tmp_path):
    from research_tracker.pdf_intake import check_upload
    from research_tracker.storage.passages import PassageIndex

    data = pdf_factory(["Social media study methods and findings. " * 12])
    extracted = check_upload(data, "synthetic-study.pdf", tracker, 1, config)
    chunks = chunk_pages(extracted.pages, config)
    client = OllamaClient(config)
    try:
        vectors = embed_chunks(chunks, client, config)
        card_vector = embed_text("Social media study methods", client, config)
        index = PassageIndex(tmp_path / "live-index")
        index.add_paper(1, chunks, vectors, card_vector, display_name="Synthetic study")
        result = index.search(vectors[0], {1}, 1)
        assert result[0].paper_id == 1
        assert result[0].text in extracted.pages[result[0].pdf_page - 1]
        assert index.search(vectors[0], set(), 1) == []
        assert tracker.paper_count(1) == 0
    finally:
        client.close()
