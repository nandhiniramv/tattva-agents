"""Pydantic contracts for Component 4 (Evidence Retriever) and Component 5 (Evaluator)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal, NamedTuple

from pydantic import BaseModel, Field

from tattva.indexing.models import Passage, PassageMatch

GroundingVerdict = Literal["supported", "partially_supported", "unsupported", "contradicted"]


class EvidenceItem(BaseModel):
    """Supporting transcript evidence gathered for one summary, key idea, or claim."""

    item_id: str = Field(min_length=1)
    item_kind: Literal["summary", "idea", "claim"]
    statement: str = Field(min_length=1)
    cited_passage_ids: list[str] = Field(default_factory=list)
    cited_passages: list[Passage] = Field(default_factory=list)
    missing_cited_ids: list[str] = Field(default_factory=list)
    retrieved_matches: list[PassageMatch] = Field(default_factory=list)
    evidence_passages: list[Passage] = Field(default_factory=list)
    citation_in_top_k: bool = False
    low_confidence: bool = False
    # Summary only: passages cited by the note's key ideas, added to the retrieved pool so
    # a summary of a long video is judged against evidence from across the whole talk.
    idea_context_passage_ids: list[str] = Field(default_factory=list)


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


class AssertionEvaluation(BaseModel):
    """Independent verification result for one atomic factual assertion."""

    assertion_id: str = Field(min_length=1)
    assertion_text: str = Field(min_length=1)
    status: GroundingVerdict
    citation_supports_assertion: bool = True
    qualifier_or_number_accurate: bool = True
    speaker_attribution_accurate: bool = True
    modality_accurate: bool = True
    rationale: str = Field(min_length=1)
    supporting_passage_ids: list[str] = Field(default_factory=list)


class JudgeItemPayload(BaseModel):
    """Raw structured verdict returned by the independent grounding judge."""

    grounding_verdict: GroundingVerdict
    citation_supports_statement: bool
    hedging_preserved: bool = True
    assertions: list[AssertionEvaluation] = Field(min_length=1)
    rationale: str = Field(min_length=1)
    best_supporting_passage_ids: list[str] = Field(default_factory=list)
    suggested_fix: str | None = None


class ItemEvaluation(BaseModel):
    """Combined deterministic + LLM-judge evaluation for one summary, key idea, or claim."""

    item_id: str = Field(min_length=1)
    item_kind: Literal["summary", "idea", "claim"]
    statement: str = Field(min_length=1)
    speaker_hedging: bool = False
    citation_checks: list[CitationCheckResult] = Field(default_factory=list)
    deterministic_citations_valid: bool
    citation_supports_statement: bool
    grounding_verdict: GroundingVerdict
    hedging_preserved: bool = True
    assertions: list[AssertionEvaluation] = Field(default_factory=list)
    rationale: str = Field(min_length=1)
    best_supporting_passage_ids: list[str] = Field(default_factory=list)
    suggested_fix: str | None = None
    needs_revision: bool
    evaluation_error: str | None = None
    ragas_faithfulness: float | None = Field(default=None, ge=0.0, le=1.0)


class EvaluationThresholds(BaseModel):
    """Acceptance targets from §6 of the Tattva design document."""

    min_groundedness: float = Field(default=0.95, ge=0.0, le=1.0)
    min_attribution_accuracy: float = Field(default=0.95, ge=0.0, le=1.0)
    max_unsupported_claim_rate: float = Field(default=0.05, ge=0.0, le=1.0)
    # Items allowed to still fail after the one revision (they are flagged for the reader).
    # 0, the default, is the strict gate the benchmark reports: every item must pass.
    max_failing_items: int = Field(default=0, ge=0)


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
    contradicted_count: int = Field(default=0, ge=0)
    total_claims: int = Field(ge=0)
    unsupported_claims_count: int = Field(ge=0)
    total_citations: int = Field(ge=0)
    valid_citations_count: int = Field(ge=0)
    groundedness: float = Field(ge=0.0, le=1.0)
    attribution_accuracy: float = Field(ge=0.0, le=1.0)
    unsupported_claim_rate: float = Field(ge=0.0, le=1.0)
    # Assertion-level rates (see evaluation.assertion_metrics); default 0 for older files.
    total_assertions: int = Field(default=0, ge=0)
    partially_supported_assertions_count: int = Field(default=0, ge=0)
    unsupported_assertions_count: int = Field(default=0, ge=0)
    contradicted_assertions_count: int = Field(default=0, ge=0)
    unsupported_assertion_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    not_fully_supported_assertion_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    # Idea/claim assertions backed by their own cited passages (partial-credit citations).
    assertion_citation_accuracy: float = Field(default=0.0, ge=0.0, le=1.0)
    ragas_faithfulness: float | None = Field(default=None, ge=0.0, le=1.0)
    # The quality gate: the three targets above and at most ``max_failing_items`` items
    # still failing (0 by default, so every item must pass). Use :func:`gate_status` to
    # recount a saved file under the current thresholds.
    passed_gate: bool
    # Every item passes, whatever ``max_failing_items`` is. None in files saved before it.
    passed_strict_gate: bool | None = None
    failing_item_ids: list[str] = Field(default_factory=list)
    expected_items: int = Field(default=0, ge=0)
    scored_items_count: int = Field(default=0, ge=0)
    failed_items_count: int = Field(default=0, ge=0)
    judge_retry_count: int = Field(default=0, ge=0)
    evaluation_incomplete: bool = False
    max_workers: int = Field(default=1, ge=1)
    evaluated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class GateStatus(NamedTuple):
    passed: bool  # targets met, at most ``max_failing_items`` items still failing
    strict: bool  # targets met, every item passes


def gate_status(
    report: EvaluationReport, thresholds: EvaluationThresholds | None = None
) -> GateStatus:
    """Both quality gates, recomputed from a report's stored rates (old files included)."""
    t = thresholds or EvaluationThresholds()
    targets = (
        report.groundedness >= t.min_groundedness
        and report.attribution_accuracy >= t.min_attribution_accuracy
        and report.unsupported_claim_rate <= t.max_unsupported_claim_rate
        and not report.evaluation_incomplete
    )
    failing = len(report.failing_item_ids)
    return GateStatus(
        passed=targets and failing <= t.max_failing_items, strict=targets and failing == 0
    )
