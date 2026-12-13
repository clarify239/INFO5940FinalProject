from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings
from chromadb.api.types import EmbeddingFunction
from chromadb.utils.embedding_functions import register_embedding_function

from research_tracker.models import Chunk, Passage
from research_tracker.model_client.base import validate_vectors
from research_tracker.vectors import check_vector


@register_embedding_function
class RefuseEmbedding(EmbeddingFunction):
    def __init__(self):
        pass

    def __call__(self, input):
        raise RuntimeError("Automatic embeddings are disabled. Supply vectors.")

    def embed_query(self, input):
        return self(input)

    @staticmethod
    def name():
        return "research_tracker_refuse"

    def get_config(self):
        return {}

    @staticmethod
    def build_from_config(config):
        if config:
            raise ValueError(
                "The refusing embedding function accepts no configuration."
            )
        return RefuseEmbedding()


def _check_paper_id(paper_id: int) -> None:
    if type(paper_id) is not int or paper_id < 1:
        raise ValueError("Paper IDs must be positive integers.")


def _result_limit(k: int) -> int:
    if type(k) is not int or k < 1:
        raise ValueError("Search count must be a positive integer.")
    return min(k, 10)


class PassageIndex:
    def __init__(self, path: Path):
        self._client = chromadb.PersistentClient(
            path=str(path), settings=ChromaSettings(anonymized_telemetry=False)
        )
        refusal = RefuseEmbedding()
        self._passages = self._client.get_or_create_collection(
            "passages",
            embedding_function=refusal,
            configuration={"hnsw": {"space": "cosine"}},
        )
        self._cards = self._client.get_or_create_collection(
            "cards",
            embedding_function=refusal,
            configuration={"hnsw": {"space": "cosine"}},
        )

    def _check_dimensions(self, dimension: int) -> None:
        for collection in [self._passages, self._cards]:
            sample = collection.get(limit=1, include=["embeddings"])
            embeddings = sample["embeddings"]
            if embeddings is None or len(embeddings) == 0:
                continue
            if len(embeddings[0]) != dimension:
                raise ValueError("Saved vectors use a different dimension.")

    def add_paper(
        self,
        paper_id: int,
        chunks: list[Chunk],
        embeddings: list[list[float]],
        card_embedding: list[float],
        *,
        display_name: str | None = None,
    ) -> None:
        _check_paper_id(paper_id)
        if not chunks:
            raise ValueError("A paper requires at least one source chunk.")
        validate_vectors(embeddings, len(chunks))
        dimension = len(card_embedding)
        check_vector(card_embedding)
        for vector in embeddings:
            check_vector(vector, dimension)
        self._check_dimensions(dimension)
        name = display_name if display_name is not None else f"Paper {paper_id}"
        if not name.strip():
            raise ValueError("Display name must not be blank.")
        existing_passages = self._passages.get(where={"paper_id": paper_id}, include=[])
        existing_card = self._cards.get(ids=[str(paper_id)], include=[])
        if existing_passages["ids"] or existing_card["ids"]:
            raise ValueError("This paper already has index entries.")
        ids = []
        documents = []
        metadata = []
        for source in chunks:
            chunk = Chunk.model_validate_json(source.model_dump_json())
            identity = f"{paper_id}:{chunk.chunk_id}"
            if identity in ids:
                raise ValueError("Chunk IDs must be unique within one paper.")
            ids.append(identity)
            documents.append(chunk.text)
            metadata.append(
                {
                    "paper_id": paper_id,
                    "chunk_id": chunk.chunk_id,
                    "pdf_page": chunk.pdf_page,
                    "start_offset": chunk.start_offset,
                    "end_offset": chunk.end_offset,
                    "display_name": name,
                }
            )
        # u5 removes staged entries if either write fails before the sqlite commit.
        self._passages.add(
            ids=ids, embeddings=embeddings, documents=documents, metadatas=metadata
        )
        self._cards.add(
            ids=[str(paper_id)],
            embeddings=[card_embedding],
            metadatas=[{"paper_id": paper_id}],
        )

    def delete_paper(self, paper_id: int) -> None:
        _check_paper_id(paper_id)
        self._passages.delete(where={"paper_id": paper_id})
        self._cards.delete(ids=[str(paper_id)])

    def _query(self, collection, embedding, allowed, k):
        limit = _result_limit(k)
        check_vector(embedding)
        for paper_id in allowed:
            _check_paper_id(paper_id)
        if not allowed:
            return []
        where = {"paper_id": {"$in": sorted(allowed)}}
        eligible = collection.get(where=where, include=[])["ids"]
        if not eligible:
            return []
        result = collection.query(
            query_embeddings=[embedding],
            where=where,
            n_results=min(limit, len(eligible)),
            include=["documents", "metadatas", "distances"],
        )
        rows = []
        for position, identity in enumerate(result["ids"][0]):
            metadata = result["metadatas"][0][position]
            if metadata["paper_id"] not in allowed:
                raise ValueError("Index returned a paper outside the allowed set.")
            distance = result["distances"][0][position]
            document = result["documents"][0][position]
            rows.append((distance, identity, metadata, document))
        rows.sort(key=lambda row: (row[0], row[1]))
        return rows

    def search(
        self, embedding: list[float], allowed: set[int], k: int
    ) -> list[Passage]:
        rows = self._query(self._passages, embedding, allowed, k)
        passages = []
        for distance, identity, metadata, text in rows:
            passages.append(
                Passage(
                    paper_id=metadata["paper_id"],
                    chunk_id=metadata["chunk_id"],
                    pdf_page=metadata["pdf_page"],
                    display_name=metadata["display_name"],
                    text=text,
                )
            )
        return passages

    def similar_paper_ids(
        self, embedding: list[float], allowed: set[int], k: int
    ) -> list[int]:
        rows = self._query(self._cards, embedding, allowed, k)
        paper_ids = []
        for distance, identity, metadata, text in rows:
            paper_ids.append(metadata["paper_id"])
        return paper_ids

    def get_passage(self, paper_id: int, chunk_id: str) -> Passage | None:
        _check_paper_id(paper_id)
        result = self._passages.get(
            ids=[f"{paper_id}:{chunk_id}"], include=["documents", "metadatas"]
        )
        if not result["ids"]:
            return None
        metadata = result["metadatas"][0]
        if metadata["paper_id"] != paper_id or metadata["chunk_id"] != chunk_id:
            raise ValueError("Stored passage identity does not match the lookup.")
        return Passage(
            paper_id=paper_id,
            chunk_id=chunk_id,
            pdf_page=metadata["pdf_page"],
            display_name=metadata["display_name"],
            text=result["documents"][0],
        )
