"""Contracts for indexed transcript passages and retrieval results."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class Passage(BaseModel):
    """A normalized transcript span with stable source timestamps."""

    model_config = ConfigDict(frozen=True)

    id: str
    video_id: str
    text: str = Field(min_length=1)
    start_seconds: float = Field(ge=0)
    end_seconds: float = Field(ge=0)
    segment_start_index: int = Field(ge=0)
    segment_end_index: int = Field(ge=0)
    transcript_sha256: str
    source_url: str
    timestamp_url: str


class PassageMatch(BaseModel):
    """A passage returned by Chroma; lower cosine distance is a closer match."""

    model_config = ConfigDict(frozen=True)

    passage: Passage
    distance: float
