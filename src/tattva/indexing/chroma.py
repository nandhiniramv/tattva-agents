"""Persistent Chroma storage for timestamped transcript passages."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from tattva.indexing.models import Passage, PassageMatch

if TYPE_CHECKING:
    from chromadb.api.types import Documents, EmbeddingFunction


class ChromaPassageStore:
    """Local persistent vector store backed by a Chroma collection."""

    def __init__(
        self,
        persist_directory: str | Path = "data/chroma",
        *,
        collection_name: str = "tattva_passages",
        embedding_function: EmbeddingFunction[Documents] | None = None,
    ):
        import chromadb

        self.persist_directory = Path(persist_directory)
        self._client = chromadb.PersistentClient(path=str(self.persist_directory))
        if embedding_function is None:
            self._collection = self._client.get_or_create_collection(
                name=collection_name,
                metadata={"hnsw:space": "cosine"},
            )
        else:
            self._collection = self._client.get_or_create_collection(
                name=collection_name,
                metadata={"hnsw:space": "cosine"},
                embedding_function=embedding_function,
            )

    def __enter__(self) -> ChromaPassageStore:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        """Close the persistent Chroma client."""
        self._client.close()

    def replace_video_passages(self, video_id: str, passages: Sequence[Passage]) -> None:
        """Upsert current passages, then remove stale versions for that video."""
        if any(passage.video_id != video_id for passage in passages):
            raise ValueError("All passages must belong to the requested video_id")

        existing_ids = self._collection.get(where={"video_id": video_id})["ids"]
        if passages:
            self._collection.upsert(
                ids=[passage.id for passage in passages],
                documents=[passage.text for passage in passages],
                metadatas=[self._metadata(passage) for passage in passages],
            )

        current_ids = {passage.id for passage in passages}
        stale_ids = [passage_id for passage_id in existing_ids if passage_id not in current_ids]
        if stale_ids:
            self._collection.delete(ids=stale_ids)

    def get_video_passages(self, video_id: str) -> list[Passage]:
        """Return all stored passages for ``video_id`` in timestamp order."""
        result = self._collection.get(
            where={"video_id": video_id},
            include=["documents", "metadatas"],
        )
        ids = result.get("ids") or []
        documents = result.get("documents") or []
        metadatas = result.get("metadatas") or []
        passages = [
            Passage(id=passage_id, text=document, **metadata)
            for passage_id, document, metadata in zip(ids, documents, metadatas, strict=True)
            if document is not None and metadata is not None
        ]
        passages.sort(key=lambda p: (p.start_seconds, p.segment_start_index, p.id))
        return passages

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        video_id: str | None = None,
    ) -> list[PassageMatch]:
        """Retrieve the nearest passages, optionally scoped to a single video."""
        if not query.strip():
            raise ValueError("query must not be empty")
        if top_k < 1:
            raise ValueError("top_k must be at least 1")

        where = {"video_id": video_id} if video_id else None
        result = self._collection.query(
            query_texts=[query.strip()],
            n_results=top_k,
            where=where,
        )
        ids = result["ids"][0]
        documents = result["documents"][0]
        metadatas = result["metadatas"][0]
        distances = result["distances"][0]
        return [
            PassageMatch(
                passage=Passage(id=passage_id, text=document, **metadata),
                distance=distance,
            )
            for passage_id, document, metadata, distance in zip(
                ids, documents, metadatas, distances, strict=True
            )
            if metadata is not None and distance is not None
        ]

    @staticmethod
    def _metadata(passage: Passage) -> dict[str, str | int | float]:
        return {
            "video_id": passage.video_id,
            "start_seconds": passage.start_seconds,
            "end_seconds": passage.end_seconds,
            "segment_start_index": passage.segment_start_index,
            "segment_end_index": passage.segment_end_index,
            "transcript_sha256": passage.transcript_sha256,
            "source_url": passage.source_url,
            "timestamp_url": passage.timestamp_url,
        }
