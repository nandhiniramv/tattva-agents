"""Normalize transcripts into deterministic, overlapping timestamped passages."""

from __future__ import annotations

import hashlib
import html
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from tattva.gateway.models import Transcript, TranscriptSegment
from tattva.gateway.url import timestamp_url
from tattva.indexing.models import Passage
from tattva.observability import traceable

_NON_SPEECH_CUE_RE = re.compile(
    r"\[(?:music|applause|laughter|inaudible|silence|noise)(?:\s+[^\]]*)?\]",
    re.IGNORECASE,
)
_WHITESPACE_RE = re.compile(r"\s+")


def normalize_text(text: str) -> str:
    """Decode entities, remove common non-speech caption cues, and normalize whitespace."""
    without_cues = _NON_SPEECH_CUE_RE.sub(" ", html.unescape(text))
    return _WHITESPACE_RE.sub(" ", without_cues).strip()


@dataclass(frozen=True)
class _Word:
    text: str
    segment: TranscriptSegment


class PassageStore(Protocol):
    def replace_video_passages(self, video_id: str, passages: Sequence[Passage]) -> None: ...


class ReadablePassageStore(PassageStore, Protocol):
    def get_video_passages(self, video_id: str) -> list[Passage]: ...


def passages_match(stored: Sequence[Passage], expected: Sequence[Passage]) -> bool:
    """True when stored passages are exactly the ones this transcript/chunking produces.

    Passage IDs hash the video ID, transcript SHA-256, chunk settings and text, so an
    ID-set match proves the stored passages come from the same transcript version and
    chunking.
    """
    return bool(stored) and {p.id for p in stored} == {p.id for p in expected}


def _trace_passage_inputs(inputs: Any) -> dict[str, Any]:
    if not isinstance(inputs, dict):
        return {}
    indexer = inputs.get("self")
    transcript = inputs.get("transcript")
    return {
        "video_id": getattr(transcript, "video_id", None),
        "transcript_sha256": getattr(transcript, "content_sha256", None),
        "segment_count": len(getattr(transcript, "segments", ()) or ()),
        "max_words": getattr(indexer, "max_words", None),
        "overlap_words": getattr(indexer, "overlap_words", None),
    }


def _trace_passage_outputs(output: Any) -> dict[str, int]:
    passages = output if isinstance(output, list) else []
    return {
        "passage_count": len(passages),
        "passage_word_count": sum(len(passage.text.split()) for passage in passages),
    }


class PassageIndexer:
    """Build word-bounded passages while retaining original caption timestamps."""

    def __init__(self, *, max_words: int = 120, overlap_words: int = 20):
        if max_words < 1:
            raise ValueError("max_words must be at least 1")
        if overlap_words < 0 or overlap_words >= max_words:
            raise ValueError("overlap_words must be between 0 and max_words - 1")
        self.max_words = max_words
        self.overlap_words = overlap_words

    @traceable(
        name="indexing.chunk_passages",
        run_type="chain",
        process_inputs=_trace_passage_inputs,
        process_outputs=_trace_passage_outputs,
    )
    def build(self, transcript: Transcript) -> list[Passage]:
        """Create passages without inventing timestamps inside a caption segment."""
        words = [
            _Word(word, segment)
            for segment in transcript.segments
            for word in normalize_text(segment.text).split()
        ]
        if not words:
            return []

        transcript_sha256 = transcript.content_sha256
        passages: list[Passage] = []
        stride = self.max_words - self.overlap_words
        offset = 0
        while offset < len(words):
            chunk = words[offset : offset + self.max_words]
            passage_text = " ".join(word.text for word in chunk)
            passage_number = len(passages)
            identity = (
                f"{transcript.video_id}:{transcript_sha256}:"
                f"{self.max_words}:{self.overlap_words}:{passage_number}:{passage_text}"
            )
            first_segment = chunk[0].segment
            last_segment = chunk[-1].segment
            passages.append(
                Passage(
                    id=f"{transcript.video_id}-{hashlib.sha256(identity.encode()).hexdigest()[:32]}",
                    video_id=transcript.video_id,
                    text=passage_text,
                    start_seconds=first_segment.start,
                    end_seconds=last_segment.end,
                    segment_start_index=first_segment.index,
                    segment_end_index=last_segment.index,
                    transcript_sha256=transcript_sha256,
                    source_url=transcript.source_url,
                    timestamp_url=timestamp_url(transcript.video_id, first_segment.start),
                )
            )
            if offset + self.max_words >= len(words):
                break
            offset += stride
        return passages

    def load_or_index(
        self, transcript: Transcript, store: ReadablePassageStore
    ) -> tuple[list[Passage], bool]:
        """Reuse stored passages only if they match this transcript version and chunking.

        Returns ``(passages, reindexed)``. Stale passages (another transcript SHA-256 or
        other chunk settings) are replaced rather than silently reused.
        """
        expected = self.build(transcript)
        stored = store.get_video_passages(transcript.video_id)
        if passages_match(stored, expected):
            return stored, False
        store.replace_video_passages(transcript.video_id, expected)
        return expected, True

    def index(self, transcript: Transcript, store: PassageStore) -> list[Passage]:
        """Build and replace one video's passages in the provided store."""
        passages = self.build(transcript)
        store.replace_video_passages(transcript.video_id, passages)
        return passages
