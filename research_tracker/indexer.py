from research_tracker.models import Chunk, Passage
from research_tracker.settings import Settings, load_settings
from research_tracker.model_client.base import ModelClient, validate_vectors
from research_tracker.vectors import check_vector, cosine, unit_vector


def _chunk_end(text: str, start: int, limit: int) -> int:
    end = start
    size = 0
    while end < len(text):
        width = len(text[end].encode("utf-8"))
        if size + width > limit:
            break
        size += width
        end += 1
    if end == start:
        raise ValueError("A source character exceeds the chunk byte limit.")
    return end


def _spans(text: str, limit: int, overlap: int):
    start = 0
    while start < len(text):
        end = _chunk_end(text, start, limit)
        yield start, end
        if end == len(text):
            return
        next_start = end - overlap
        if next_start <= start:
            next_start = start + 1
        start = next_start


def chunk_pages(pages: list[str], settings: Settings) -> list[Chunk]:
    chunks = []
    for page_number, text in enumerate(pages, start=1):
        if not text.strip():
            continue
        position = 1
        for start, end in _spans(text, settings.chunk_bytes, settings.chunk_overlap):
            chunks.append(
                Chunk(
                    chunk_id=f"p{page_number}-c{position}",
                    pdf_page=page_number,
                    text=text[start:end],
                    start_offset=start,
                    end_offset=end,
                )
            )
            position += 1
    return chunks


def _embed_batches(
    texts: list[str], client: ModelClient, settings: Settings
) -> list[list[float]]:
    vectors = []
    dimension = None
    for start in range(0, len(texts), settings.embedding_batch):
        batch = texts[start : start + settings.embedding_batch]
        result = client.embed(batch)
        validate_vectors(result, len(batch))
        for vector in result:
            if dimension is None:
                dimension = len(vector)
            check_vector(vector, dimension)
            vectors.append(vector)
    return vectors


def embed_chunks(
    chunks: list[Chunk], client: ModelClient, settings: Settings | None = None
) -> list[list[float]]:
    config = settings or load_settings()
    texts = []
    for chunk in chunks:
        if len(chunk.text.encode("utf-8")) > config.chunk_bytes:
            raise ValueError("Chunk exceeds the embedding input limit.")
        texts.append(chunk.text)
    return _embed_batches(texts, client, config)


def embed_text(
    text: str, client: ModelClient, settings: Settings | None = None
) -> list[float]:
    if not text.strip():
        raise ValueError("Embedding text must not be empty.")
    config = settings or load_settings()
    texts = []
    for start, end in _spans(text, config.chunk_bytes, 0):
        texts.append(text[start:end])
    vectors = _embed_batches(texts, client, config)
    average = [0.0] * len(vectors[0])
    for vector in vectors:
        for position, value in enumerate(vector):
            average[position] += value / len(vectors)
    return unit_vector(average)


class InMemoryPassages:
    def __init__(
        self,
        chunks: list[Chunk],
        embeddings: list[list[float]],
        *,
        display_name: str = "New paper",
        max_results: int = 10,
    ):
        if not display_name.strip() or max_results < 1 or max_results > 10:
            raise ValueError(
                "A display name and a result limit from 1 to 10 are required."
            )
        validate_vectors(embeddings, len(chunks))
        self._passages = {}
        self._vectors = {}
        self._limit = max_results
        dimension = len(embeddings[0]) if embeddings else None
        for chunk, vector in zip(chunks, embeddings):
            check_vector(vector, dimension)
            if chunk.chunk_id in self._passages:
                raise ValueError("Chunk IDs must be unique within the paper.")
            self._passages[chunk.chunk_id] = Passage(
                paper_id="NEW",
                chunk_id=chunk.chunk_id,
                pdf_page=chunk.pdf_page,
                display_name=display_name,
                text=chunk.text,
            )
            self._vectors[chunk.chunk_id] = list(vector)

    def search(self, query_embedding: list[float], k: int) -> list[Passage]:
        if type(k) is not int or k < 1:
            raise ValueError("Search count must be a positive integer.")
        check_vector(query_embedding)
        ranked = []
        for chunk_id, vector in self._vectors.items():
            score = cosine(query_embedding, vector)
            ranked.append((-score, chunk_id))
        ranked.sort()
        result = []
        for score, chunk_id in ranked[: min(k, self._limit)]:
            result.append(self._passages[chunk_id])
        return result
