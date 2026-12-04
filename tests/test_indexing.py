from __future__ import annotations

import pytest
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

from tattva.gateway.models import CaptionTrack, Transcript, TranscriptSegment, VideoMetadata
from tattva.indexing import ChromaPassageStore, PassageIndexer, normalize_text
from tattva.indexing.passages import _trace_passage_outputs


def make_transcript(texts: list[str]) -> Transcript:
    video_id = "i1tZN41VKcE"
    segments = [
        TranscriptSegment(index=index, start=index * 2, duration=1, text=text)
        for index, text in enumerate(texts)
    ]
    return Transcript(
        video_id=video_id,
        source_url=f"https://youtu.be/{video_id}",
        metadata=VideoMetadata(video_id=video_id),
        track=CaptionTrack(language_code="en", language="English", is_generated=False),
        segments=segments,
    )


def test_normalize_text_removes_non_speech_cues_and_decodes_entities():
    assert normalize_text("[Music]  A &amp; B\n[applause]") == "A & B"


def test_build_passages_preserves_timestamps_and_stable_ids():
    transcript = make_transcript(["[Music]", "First &amp; useful idea."])
    indexer = PassageIndexer(max_words=3, overlap_words=1)

    first = indexer.build(transcript)
    again = indexer.build(transcript)

    assert [passage.text for passage in first] == ["First & useful", "useful idea."]
    assert first[0].text == "First & useful"
    assert first[0].id == again[0].id
    assert first[0].start_seconds == 2
    assert first[0].end_seconds == 3
    assert first[0].segment_start_index == first[0].segment_end_index == 1
    assert first[0].timestamp_url.endswith("&t=2s")
    assert first[0].source_url == transcript.source_url
    assert first[0].transcript_sha256 == transcript.content_sha256
    assert [passage.id for passage in first] == [passage.id for passage in again]
    assert _trace_passage_outputs(first) == {
        "passage_count": 2,
        "passage_word_count": 5,
    }


def test_build_passages_overlap_words_and_retain_source_segment_ranges():
    transcript = make_transcript(["one two three", "four five six"])
    passages = PassageIndexer(max_words=4, overlap_words=1).build(transcript)

    assert [passage.text for passage in passages] == ["one two three four", "four five six"]
    assert passages[0].segment_start_index == 0
    assert passages[0].segment_end_index == 1
    assert passages[1].segment_start_index == 1


@pytest.mark.parametrize(
    ("max_words", "overlap_words"),
    [(0, 0), (3, -1), (3, 3)],
)
def test_invalid_chunk_settings_are_rejected(max_words, overlap_words):
    with pytest.raises(ValueError):
        PassageIndexer(max_words=max_words, overlap_words=overlap_words)


def test_empty_normalized_transcript_builds_no_passages():
    assert PassageIndexer().build(make_transcript(["[Music]", "[Applause]"])) == []


class _FakeEmbeddingFunction(EmbeddingFunction[Documents]):
    def __init__(self) -> None:
        pass

    def __call__(self, input: Documents) -> Embeddings:
        return [[float(len(text)), float(sum(map(ord, text)) % 997)] for text in input]

    @staticmethod
    def name() -> str:
        return "tattva-test-embedding"

    @staticmethod
    def build_from_config(config: dict) -> _FakeEmbeddingFunction:
        return _FakeEmbeddingFunction()

    def get_config(self) -> dict:
        return {}


def test_embedding_upsert_reports_model_count_and_duration(tmp_path):
    passages = PassageIndexer().build(make_transcript(["one two three"]))
    with ChromaPassageStore(
        tmp_path,
        embedding_function=_FakeEmbeddingFunction(),
    ) as store:
        metrics = store._upsert_passages(passages)

    assert metrics["embedding_model"] == "tattva-test-embedding"
    assert metrics["document_count"] == 1
    assert metrics["embedding_upsert_ms"] >= 0


def test_chroma_store_persists_timestamp_metadata_and_replaces_old_version(tmp_path):
    embedding_function = _FakeEmbeddingFunction()
    store = ChromaPassageStore(tmp_path, embedding_function=embedding_function)
    first_transcript = make_transcript(["first version"])
    first = PassageIndexer().index(first_transcript, store)

    initial_matches = store.search("first version", video_id=first_transcript.video_id)
    assert len(initial_matches) == 1
    assert initial_matches[0].passage.timestamp_url == first[0].timestamp_url

    updated_transcript = make_transcript(["updated version"])
    updated = PassageIndexer().index(updated_transcript, store)
    matches = store.search("updated version", video_id=updated_transcript.video_id)

    assert [match.passage.id for match in matches] == [updated[0].id]
    assert matches[0].passage.text == "updated version"
    store.close()

    with ChromaPassageStore(tmp_path, embedding_function=embedding_function) as reopened:
        persisted_matches = reopened.search("updated version", video_id=updated_transcript.video_id)

    assert [match.passage.id for match in persisted_matches] == [updated[0].id]


def test_chroma_get_video_passages_orders_and_isolates_videos(tmp_path):
    ef = _FakeEmbeddingFunction()
    t1 = make_transcript(["alpha one two three", "beta four five six"])
    t2 = Transcript(
        video_id="otherVid001",
        source_url="https://youtu.be/otherVid001",
        metadata=VideoMetadata(video_id="otherVid001", title="Other"),
        track=CaptionTrack(language_code="en", language="English", is_generated=False),
        segments=[TranscriptSegment(index=0, start=0.0, duration=3.0, text="gamma seven eight")],
    )
    with ChromaPassageStore(tmp_path, embedding_function=ef) as store:
        p1 = PassageIndexer(max_words=4, overlap_words=0).index(t1, store)
        p2 = PassageIndexer(max_words=4, overlap_words=0).index(t2, store)

        loaded_t1 = store.get_video_passages(t1.video_id)
        loaded_t2 = store.get_video_passages(t2.video_id)
        loaded_missing = store.get_video_passages("notIndexed1")

        assert [p.id for p in loaded_t1] == [p.id for p in p1]
        assert [p.start_seconds for p in loaded_t1] == sorted(p.start_seconds for p in loaded_t1)
        assert [p.id for p in loaded_t2] == [p.id for p in p2]
        assert loaded_missing == []

        # Replacing with empty passages (e.g. noise-only transcript) clears stale passages cleanly
        store.replace_video_passages(t2.video_id, [])
        assert store.get_video_passages(t2.video_id) == []


def test_load_or_index_reuses_only_matching_passages(tmp_path):
    ef = _FakeEmbeddingFunction()
    original = make_transcript(["alpha one two three", "beta four five six"])
    updated = make_transcript(["alpha one two three", "beta four five SEVEN"])
    assert original.content_sha256 != updated.content_sha256

    with ChromaPassageStore(tmp_path, embedding_function=ef) as store:
        first, reindexed = PassageIndexer(max_words=4, overlap_words=0).load_or_index(
            original, store
        )
        assert reindexed is True

        again, reindexed = PassageIndexer(max_words=4, overlap_words=0).load_or_index(
            original, store
        )
        assert reindexed is False
        assert [p.id for p in again] == [p.id for p in first]

        # Different chunking -> stale, rebuilt
        rechunked, reindexed = PassageIndexer(max_words=3, overlap_words=0).load_or_index(
            original, store
        )
        assert reindexed is True
        assert {p.id for p in rechunked} != {p.id for p in first}

        # Different transcript version -> stale, rebuilt and old passages removed
        fresh, reindexed = PassageIndexer(max_words=4, overlap_words=0).load_or_index(
            updated, store
        )
        assert reindexed is True
        stored = store.get_video_passages(updated.video_id)
        assert {p.id for p in stored} == {p.id for p in fresh}
        assert all(p.transcript_sha256 == updated.content_sha256 for p in stored)
