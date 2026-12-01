"""Pydantic contracts produced by the transcript gateway.

``Transcript`` is the hand-off object to the Passage indexer (component 2).
Segment ``index`` values are stable for a given frozen transcript and, together
with ``video_id``, form the basis for auditable passage IDs downstream.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator

from tattva.gateway.url import canonical_url, timestamp_url

SCHEMA_VERSION = "1.0"


def is_english(language_code: str) -> bool:
    """True for ``en`` and any regional English variant (``en-US``, ``en-GB``, ``en_IN``...)."""
    return language_code.replace("_", "-").split("-")[0].lower() == "en"


class CaptionTrack(BaseModel):
    model_config = ConfigDict(frozen=True)

    language_code: str
    language: str
    is_generated: bool = Field(description="True for YouTube auto-generated (ASR) captions.")
    is_translatable: bool = False

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_english(self) -> bool:
        return is_english(self.language_code)


class CaptionAvailability(BaseModel):
    """Result of the pre-flight check: can this video enter the pipeline?"""

    video_id: str
    supported: bool
    selected_track: CaptionTrack | None = None
    available_tracks: list[CaptionTrack] = Field(default_factory=list)
    error_code: str | None = None
    message: str


class VideoMetadata(BaseModel):
    video_id: str
    title: str | None = None
    channel: str | None = None
    channel_url: str | None = None
    thumbnail_url: str | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def url(self) -> str:
        return canonical_url(self.video_id)


class TranscriptSegment(BaseModel):
    model_config = ConfigDict(frozen=True)

    index: int = Field(ge=0)
    start: float = Field(ge=0, description="Seconds from the start of the video.")
    duration: float = Field(ge=0)
    text: str = Field(min_length=1)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def end(self) -> float:
        return round(self.start + self.duration, 3)


def format_timestamp(seconds: float) -> str:
    total = max(0, int(seconds))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


class Transcript(BaseModel):
    """A frozen, English, timestamped transcript for one YouTube video."""

    schema_version: str = SCHEMA_VERSION
    video_id: str
    source_url: str = Field(description="The URL exactly as provided by the user.")
    metadata: VideoMetadata
    track: CaptionTrack
    segments: list[TranscriptSegment] = Field(min_length=1)
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @model_validator(mode="after")
    def _validate(self) -> Transcript:
        if not self.track.is_english:
            raise ValueError(f"Transcript track must be English, got {self.track.language_code!r}")
        if self.metadata.video_id != self.video_id:
            raise ValueError("metadata.video_id does not match video_id")
        indices = [s.index for s in self.segments]
        if indices != list(range(len(self.segments))):
            raise ValueError("Segment indices must be contiguous and start at 0")
        starts = [s.start for s in self.segments]
        if any(b < a for a, b in zip(starts, starts[1:], strict=False)):
            raise ValueError("Segment start times must be non-decreasing")
        return self

    # ---- convenience -------------------------------------------------------
    @computed_field  # type: ignore[prop-decorator]
    @property
    def canonical_url(self) -> str:
        return canonical_url(self.video_id)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def duration_seconds(self) -> float:
        return max(s.end for s in self.segments)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def content_sha256(self) -> str:
        """Hash of the segment content only; identifies a frozen transcript version."""
        payload = json.dumps(
            [[s.start, s.duration, s.text] for s in self.segments], ensure_ascii=False
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def segment_url(self, segment: TranscriptSegment) -> str:
        return timestamp_url(self.video_id, segment.start)

    def window(self, start: float, end: float) -> list[TranscriptSegment]:
        """Segments overlapping ``[start, end]`` seconds (used for citation checks)."""
        return [s for s in self.segments if s.end >= start and s.start <= end]

    def full_text(self) -> str:
        return " ".join(s.text for s in self.segments)

    def to_timestamped_text(self) -> str:
        return "\n".join(f"[{format_timestamp(s.start)}] {s.text}" for s in self.segments)
