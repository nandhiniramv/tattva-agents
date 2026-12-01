"""Pydantic contracts for Tattva's structured, evidence-grounded notes."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

NOTE_SCHEMA_VERSION = "1.0"


class Citation(BaseModel):
    """Auditable link from a note item back to a timestamped transcript passage."""

    passage_id: str = Field(min_length=1)
    start_seconds: float = Field(ge=0)
    end_seconds: float = Field(ge=0)
    timestamp_url: str = Field(min_length=1)
    quote: str | None = None

    @model_validator(mode="after")
    def _validate_bounds(self) -> Citation:
        if self.end_seconds < self.start_seconds:
            raise ValueError("citation end_seconds must be >= start_seconds")
        return self


class KeyIdea(BaseModel):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    speaker_hedging: bool = False
    citations: list[Citation] = Field(min_length=1)
    flagged: bool = False
    flag_reason: str | None = None


class AttributedClaim(BaseModel):
    id: str = Field(min_length=1)
    statement: str = Field(min_length=1)
    speaker_hedging: bool = False
    citations: list[Citation] = Field(min_length=1)
    flagged: bool = False
    flag_reason: str | None = None


class StructuredNote(BaseModel):
    """Validated note output produced by Component 3 (Baseline A) or Component 6 (Pipeline B)."""

    schema_version: str = NOTE_SCHEMA_VERSION
    video_id: str = Field(min_length=1)
    title: str | None = None
    channel: str | None = None
    source_url: str = Field(min_length=1)
    transcript_sha256: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    key_ideas: list[KeyIdea] = Field(min_length=1)
    claims: list[AttributedClaim] = Field(min_length=1)
    model_name: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    pipeline_mode: Literal["baseline_a", "pipeline_b"] = "baseline_a"
    revision_count: int = Field(default=0, ge=0)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


# ---- Raw LLM draft schemas (hydrated into StructuredNote by NotesGenerator) ----


class DraftCitation(BaseModel):
    passage_id: str = Field(min_length=1)
    start_seconds: float = Field(ge=0)
    quote: str | None = None


class DraftKeyIdea(BaseModel):
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    speaker_hedging: bool = False
    citations: list[DraftCitation] = Field(min_length=1)


class DraftClaim(BaseModel):
    statement: str = Field(min_length=1)
    speaker_hedging: bool = False
    citations: list[DraftCitation] = Field(min_length=1)


class NoteDraftPayload(BaseModel):
    summary: str = Field(min_length=1)
    key_ideas: list[DraftKeyIdea] = Field(min_length=1)
    claims: list[DraftClaim] = Field(min_length=1)


# ---- Section-level & hierarchical merge contracts ----------------------------


class SectionItemDraft(BaseModel):
    """One concise idea or claim emitted by the section-level LLM call."""

    kind: Literal["idea", "claim"]
    title: str | None = None
    statement: str = Field(min_length=1)
    speaker_hedging: bool = False
    passage_ids: list[str] = Field(min_length=1)


class SectionNotePayload(BaseModel):
    """Raw JSON returned by the LLM for a single section."""

    section_summary: str = Field(min_length=1)
    items: list[SectionItemDraft] = Field(min_length=1, max_length=5)


class ResolvedSectionItem(BaseModel):
    """Validated section item with code-resolved timestamps, URLs, and quotes."""

    kind: Literal["idea", "claim"]
    title: str | None = None
    statement: str = Field(min_length=1)
    speaker_hedging: bool = False
    citations: list[Citation] = Field(min_length=1)


class SectionNote(BaseModel):
    """Validated, checkpointable note for one timestamped section."""

    section_id: str = Field(min_length=1)
    start_seconds: float = Field(ge=0)
    end_seconds: float = Field(ge=0)
    passage_ids: list[str] = Field(min_length=1)
    section_summary: str = Field(min_length=1)
    items: list[ResolvedSectionItem] = Field(min_length=1)


class MergedIdeaDraft(BaseModel):
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    speaker_hedging: bool = False
    passage_ids: list[str] = Field(min_length=1)


class MergedClaimDraft(BaseModel):
    statement: str = Field(min_length=1)
    speaker_hedging: bool = False
    passage_ids: list[str] = Field(min_length=1)


class MergedNotePayload(BaseModel):
    """Raw JSON returned by the final synthesis merge call."""

    summary: str = Field(min_length=1)
    key_ideas: list[MergedIdeaDraft] = Field(min_length=1)
    claims: list[MergedClaimDraft] = Field(min_length=1)
