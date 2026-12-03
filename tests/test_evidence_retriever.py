"""Offline tests for Component 4 (EvidenceRetriever over ChromaPassageStore)."""

from __future__ import annotations

import pytest
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

from conftest import EXAMPLE_ID, EXAMPLE_URL
from tattva.evaluation import EvidenceBundle, EvidenceRetriever
from tattva.gateway.models import CaptionTrack, Transcript, TranscriptSegment, VideoMetadata
from tattva.indexing import ChromaPassageStore, PassageIndexer
from tattva.notes.models import AttributedClaim, Citation, KeyIdea, StructuredNote


class _KeywordEmbedding(EmbeddingFunction[Documents]):
    """Deterministic 4-dim bag-of-keywords embedding for offline Chroma tests."""

    KEYWORDS = ("token", "attention", "rag", "quantization")

    def __init__(self) -> None:
        pass

    def __call__(self, input: Documents) -> Embeddings:
        vectors: list[list[float]] = []
        for text in input:
            low = text.lower()
            vec = [float(low.count(kw)) + 0.01 for kw in self.KEYWORDS]
            vectors.append(vec)
        return vectors

    @staticmethod
    def name() -> str:
        return "tattva-keyword-test-embedding"

    @staticmethod
    def build_from_config(config: dict) -> _KeywordEmbedding:
        return _KeywordEmbedding()

    def get_config(self) -> dict:
        return {}


def _make_transcript(video_id: str, texts: list[str]) -> Transcript:
    return Transcript(
        video_id=video_id,
        source_url=f"https://youtu.be/{video_id}",
        metadata=VideoMetadata(video_id=video_id, title=f"Video {video_id}"),
        track=CaptionTrack(language_code="en", language="English", is_generated=False),
        segments=[
            TranscriptSegment(index=i, start=i * 30.0, duration=30.0, text=t)
            for i, t in enumerate(texts)
        ],
    )


def _make_note(
    video_id: str, sha: str, valid_pid: str, bad_pid: str = "invented-pid"
) -> StructuredNote:
    return StructuredNote(
        video_id=video_id,
        title="AI Concepts",
        channel="Test",
        source_url=f"https://www.youtube.com/watch?v={video_id}",
        transcript_sha256=sha,
        summary="Covers RAG and quantization.",
        key_ideas=[
            KeyIdea(
                id="idea-1",
                title="RAG",
                summary="RAG retrieves relevant documents from a vector store.",
                citations=[
                    Citation(
                        passage_id=valid_pid,
                        start_seconds=30.0,
                        end_seconds=60.0,
                        timestamp_url=f"https://www.youtube.com/watch?v={video_id}&t=30s",
                    )
                ],
            )
        ],
        claims=[
            AttributedClaim(
                id="claim-1",
                statement="Quantization reduces memory usage for model deployment.",
                citations=[
                    Citation(
                        passage_id=bad_pid,
                        start_seconds=60.0,
                        end_seconds=90.0,
                        timestamp_url=f"https://www.youtube.com/watch?v={video_id}&t=60s",
                    )
                ],
            )
        ],
        model_name="fake-model",
        prompt_version="2.0",
    )


def test_retrieve_for_note_resolves_citations_detects_missing_and_isolates_video(tmp_path):
    ef = _KeywordEmbedding()
    t1 = _make_transcript(
        EXAMPLE_ID,
        [
            "Token and attention mechanisms process input tokens.",
            "RAG retrieves documents using semantic search over RAG chunks.",
            "Quantization shrinks model weights for quantization savings.",
        ],
    )
    t2 = _make_transcript("otherVid002", ["RAG quantization attention token from another video."])

    with ChromaPassageStore(tmp_path, embedding_function=ef) as store:
        p1 = PassageIndexer(max_words=10, overlap_words=0).index(t1, store)
        PassageIndexer(max_words=10, overlap_words=0).index(t2, store)

        rag_pid = p1[1].id
        note = _make_note(EXAMPLE_ID, t1.content_sha256, valid_pid=rag_pid)

        retriever = EvidenceRetriever(store, top_k=2)
        bundle = retriever.retrieve_for_note(note)

        assert isinstance(bundle, EvidenceBundle)
        assert bundle.video_id == EXAMPLE_ID
        assert len(bundle.items) == 2

        by_id = bundle.by_item_id()
        idea_ev = by_id["idea-1"]
        assert idea_ev.missing_cited_ids == []
        assert [p.id for p in idea_ev.cited_passages] == [rag_pid]
        assert idea_ev.citation_in_top_k is True
        # No duplicate passage IDs in evidence_passages and strict video isolation
        ev_ids = [p.id for p in idea_ev.evidence_passages]
        assert len(ev_ids) == len(set(ev_ids))
        assert all(p.video_id == EXAMPLE_ID for p in idea_ev.evidence_passages)

        claim_ev = by_id["claim-1"]
        assert claim_ev.missing_cited_ids == ["invented-pid"]
        assert claim_ev.cited_passages == []
        assert claim_ev.citation_in_top_k is False
        # Even though the cited ID was invented, semantic search still retrieves the real passage!
        assert any("Quantization" in p.text for p in claim_ev.evidence_passages)
        assert all(p.video_id == EXAMPLE_ID for p in claim_ev.evidence_passages)


def test_retrieve_clamps_top_k_when_video_has_fewer_passages(tmp_path):
    ef = _KeywordEmbedding()
    t1 = _make_transcript(EXAMPLE_ID, ["RAG retrieves documents."])
    with ChromaPassageStore(tmp_path, embedding_function=ef) as store:
        p1 = PassageIndexer(max_words=20, overlap_words=0).index(t1, store)
        note = _make_note(EXAMPLE_ID, t1.content_sha256, valid_pid=p1[0].id, bad_pid=p1[0].id)

        retriever = EvidenceRetriever(store, top_k=10)
        bundle = retriever.retrieve_for_note(note)
        assert len(bundle.items[0].retrieved_matches) == 1


def test_retrieve_raises_clear_error_when_video_not_indexed(tmp_path):
    ef = _KeywordEmbedding()
    note = _make_note(EXAMPLE_ID, "a" * 64, valid_pid="p0")
    with ChromaPassageStore(tmp_path, embedding_function=ef) as store:
        retriever = EvidenceRetriever(store, top_k=3)
        with pytest.raises(ValueError, match="No indexed passages"):
            retriever.retrieve_for_note(note)


def test_retrieve_for_single_statement(tmp_path):
    ef = _KeywordEmbedding()
    t1 = _make_transcript(EXAMPLE_ID, ["Token attention words.", "Quantization reduces memory."])
    with ChromaPassageStore(tmp_path, embedding_function=ef) as store:
        p1 = PassageIndexer(max_words=3, overlap_words=0).index(t1, store)
        retriever = EvidenceRetriever(store, top_k=1)
        ev = retriever.retrieve_for_statement(
            EXAMPLE_ID,
            "Quantization memory",
            cited_passage_ids=[p1[1].id],
        )
        assert ev.cited_passages[0].id == p1[1].id
        assert ev.citation_in_top_k is True
        assert ev.retrieved_matches[0].passage.video_id == EXAMPLE_ID
        assert EXAMPLE_URL.startswith("https://")


def test_retrieve_flags_low_confidence_when_distance_exceeds_threshold(tmp_path):
    ef = _KeywordEmbedding()
    t1 = _make_transcript(EXAMPLE_ID, ["Token attention words."])
    with ChromaPassageStore(tmp_path, embedding_function=ef) as store:
        PassageIndexer(max_words=10, overlap_words=0).index(t1, store)
        # Very strict max_distance triggers low_confidence when no cited_passage_ids exist
        retriever = EvidenceRetriever(store, top_k=1, max_distance=0.0001)
        ev = retriever.retrieve_for_statement(EXAMPLE_ID, "Completely unrelated query")
        assert ev.low_confidence is True
        assert ev.evidence_passages == []
