from __future__ import annotations

import json

from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

from tattva.evaluation import retrieval_eval
from tattva.evaluation.coverage import GoldenClaim, GoldenKeyIdea, VideoAnnotation
from tattva.gateway.models import CaptionTrack, Transcript, TranscriptSegment, VideoMetadata
from tattva.indexing.models import Passage

VID = "retrEval001"


class _TopicEmbedding(EmbeddingFunction[Documents]):
    TOPICS = ("cats", "rockets", "bread")

    def __init__(self) -> None:
        pass

    def __call__(self, input: Documents) -> Embeddings:
        return [[float(t.lower().count(w)) + 0.01 for w in self.TOPICS] for t in input]

    @staticmethod
    def name() -> str:
        return "tattva-retrieval-test-embedding"

    @staticmethod
    def build_from_config(config: dict) -> _TopicEmbedding:
        return _TopicEmbedding()

    def get_config(self) -> dict:
        return {}


def _transcript() -> Transcript:
    texts = [
        "cats sleep most of the day and cats purr",
        "rockets need fuel and rockets reach orbit",
        "bread rises with yeast and bread bakes",
    ]
    return Transcript(
        video_id=VID,
        source_url=f"https://youtu.be/{VID}",
        metadata=VideoMetadata(video_id=VID, title="Topics"),
        track=CaptionTrack(language_code="en", language="English", is_generated=False),
        segments=[
            TranscriptSegment(index=i, start=i * 10.0, duration=10.0, text=t)
            for i, t in enumerate(texts)
        ],
    )


def _annotation() -> VideoAnnotation:
    return VideoAnnotation(
        video_id=VID,
        canonical_url=f"https://www.youtube.com/watch?v={VID}",
        duration_seconds=30.0,
        key_ideas=[
            GoldenKeyIdea(id="i1", idea="Cats sleep, cats purr.", start_seconds=0, end_seconds=10),
            GoldenKeyIdea(id="i2", idea="Rockets reach orbit.", start_seconds=10, end_seconds=20),
            GoldenKeyIdea(id="blank"),  # unfilled placeholder is ignored
        ],
        claims=[
            # Text about bread but span on the rockets segment -> retrieval miss at k=1
            GoldenClaim(id="c1", claim="Bread bakes.", start_seconds=10, end_seconds=20),
        ],
    )


def test_spans_overlap_is_strict_at_boundaries():
    q = retrieval_eval.GoldQuery(
        video_id=VID, gold_id="g", kind="claim", text="t", start_seconds=10, end_seconds=20
    )

    def p(start, end):
        return Passage(
            id="p", video_id=VID, text="x", start_seconds=start, end_seconds=end,
            segment_start_index=0, segment_end_index=0, transcript_sha256="s",
            source_url="u", timestamp_url="u",
        )

    assert retrieval_eval.spans_overlap(p(5, 15), q)
    assert not retrieval_eval.spans_overlap(p(0, 10), q)  # touching edge is not overlap
    assert not retrieval_eval.spans_overlap(p(20, 30), q)


def test_gold_queries_skip_unfilled_items():
    queries = retrieval_eval.gold_queries(_annotation())
    assert [q.gold_id for q in queries] == ["i1", "i2", "c1"]
    assert [q.kind for q in queries] == ["key_idea", "key_idea", "claim"]


def test_cli_computes_recall_and_mrr(tmp_path, monkeypatch):
    t_dir, a_dir, out_dir = tmp_path / "t", tmp_path / "a", tmp_path / "out"
    t_dir.mkdir()
    a_dir.mkdir()
    (t_dir / f"{VID}.json").write_text(_transcript().model_dump_json(), encoding="utf-8")
    (a_dir / f"{VID}.json").write_text(_annotation().model_dump_json(), encoding="utf-8")

    orig = retrieval_eval.ChromaPassageStore
    monkeypatch.setattr(
        retrieval_eval,
        "ChromaPassageStore",
        lambda path: orig(path, embedding_function=_TopicEmbedding()),
    )

    rc = retrieval_eval.main(
        [
            "--transcripts-dir", str(t_dir),
            "--annotations-dir", str(a_dir),
            "--out-dir", str(out_dir),
            "--max-words", "9",
            "--overlap-words", "0",
            "--ks", "1", "3",
            "--max-distance", "2.0",
        ]
    )
    assert rc == 0
    data = json.loads((out_dir / "retrieval_recall_9_0.json").read_text(encoding="utf-8"))
    ranks = {r["gold_id"]: r["rank"] for r in data["results"]}
    assert ranks["i1"] == 1 and ranks["i2"] == 1
    assert ranks["c1"] is not None and ranks["c1"] > 1

    overall = next(
        s for s in data["summaries"] if s["kind"] == "all" and s["cutoff"] == "none"
    )
    assert overall["n"] == 3
    assert overall["recall_at_k"]["1"] == round(2 / 3, 4)
    assert overall["recall_at_k"]["3"] == 1.0
    md = (out_dir / "retrieval_recall_9_0.md").read_text(encoding="utf-8")
    assert "Retrieval recall@k" in md and f"`{VID}`" in md
