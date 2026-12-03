"""Pydantic contracts for Component 4 (Evidence Retriever) and Component 5 (Evaluator)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field

from tattva.indexing.models import Passage, PassageMatch

GroundingVerdict = Literal["supported", "partially_supported", "unsupported"]


class EvidenceItem(BaseModel):
    """Supporting transcript evidence gathered for one key idea or attributed claim."""

    item_id: str = Field(min_length=1)
    item_kind: Literal["idea", "claim"]
    statement: str = Field(min_length=1)
    cited_passage_ids: list[str] = Field(default_factory=list)
    cited_passages: list[Passage] = Field(default_factory=list)
    missing_cited_ids: list[str] = Field(default_factory=list)
    retrieved_matches: list[PassageMatch] = Field(default_factory=list)
    evidence_passages: list[Passage] = Field(default_factory=list)
    citation_in_top_k: bool = False
    low_confidence: bool = False


class EvidenceBundle(BaseModel):
    """All retrieved evidence for a single ``StructuredNote``."""

    video_id: str = Field(min_length=1)
    transcript_sha256: str = Field(min_length=1)
    top_k: int = Field(ge=1)
    items: list[EvidenceItem] = Field(default_factory=list)

    def by_item_id(self) -> dict[str, EvidenceItem]:
        return {item.item_id: item for item in self.items}


# ---- Component 5: Notes Evaluator contracts ----------------------------------


class CitationCheckResult(BaseModel):
    """Deterministic audit of a single ``Citation`` against source passages."""

    passage_id: str = Field(min_length=1)
    passage_exists: bool
    timestamp_in_video_range: bool
    timestamp_matches_passage: bool
    url_valid: bool
    quote_verbatim: bool
    deterministic_valid: bool
    issues: list[str] = Field(default_factory=list)


class JudgeItemPayload(BaseModel):
    """Raw structured verdict returned by the independent grounding judge."""

    grounding_verdict: GroundingVerdict
    citation_supports_statement: bool
    hedging_preserved: bool = True
    rationale: str = Field(min_length=1)
    best_supporting_passage_ids: list[str] = Field(default_factory=list)
    suggested_fix: str | None = None


class ItemEvaluation(BaseModel):
    """Combined deterministic + LLM-judge evaluation for one key idea or claim."""

    item_id: str = Field(min_length=1)
    item_kind: Literal["idea", "claim"]
    statement: str = Field(min_length=1)
    speaker_hedging: bool = False
    citation_checks: list[CitationCheckResult] = Field(default_factory=list)
    deterministic_citations_valid: bool
    citation_supports_statement: bool
    grounding_verdict: GroundingVerdict
    hedging_preserved: bool = True
    rationale: str = Field(min_length=1)
    best_supporting_passage_ids: list[str] = Field(default_factory=list)
    suggested_fix: str | None = None
    needs_revision: bool
    ragas_faithfulness: float | None = Field(default=None, ge=0.0, le=1.0)


class EvaluationThresholds(BaseModel):
    """Acceptance targets from §6 of the Tattva design document."""

    min_groundedness: float = Field(default=0.95, ge=0.0, le=1.0)
    min_attribution_accuracy: float = Field(default=0.95, ge=0.0, le=1.0)
    max_unsupported_claim_rate: float = Field(default=0.05, ge=0.0, le=1.0)


class EvaluationReport(BaseModel):
    """Full grounding + citation evaluation report for a ``StructuredNote``."""

    video_id: str = Field(min_length=1)
    transcript_sha256: str = Field(min_length=1)
    pipeline_mode: Literal["baseline_a", "pipeline_b"]
    judge_model: str = Field(min_length=1)
    judge_prompt_version: str = Field(min_length=1)
    items: list[ItemEvaluation] = Field(default_factory=list)
    total_items: int = Field(ge=0)
    supported_count: int = Field(ge=0)
    partially_supported_count: int = Field(ge=0)
    unsupported_count: int = Field(ge=0)
    total_claims: int = Field(ge=0)
    unsupported_claims_count: int = Field(ge=0)
    total_citations: int = Field(ge=0)
    valid_citations_count: int = Field(ge=0)
    groundedness: float = Field(ge=0.0, le=1.0)
    attribution_accuracy: float = Field(ge=0.0, le=1.0)
    unsupported_claim_rate: float = Field(ge=0.0, le=1.0)
    ragas_faithfulness: float | None = Field(default=None, ge=0.0, le=1.0)
    passed_gate: bool
    failing_item_ids: list[str] = Field(default_factory=list)
    evaluated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
