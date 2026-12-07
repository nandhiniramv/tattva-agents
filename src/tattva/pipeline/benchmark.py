"""Mandatory A/B evaluation framework (Baseline A vs. Pipeline B)."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, Field

from tattva.evaluation.assertion_metrics import compute_assertion_metrics
from tattva.evaluation.models import EvaluationReport, gate_status
from tattva.gateway.models import Transcript
from tattva.indexing.models import Passage
from tattva.pipeline.graph import TattvaPipeline


class ABComparisonReport(BaseModel):
    """Before-vs-after comparison for one video (Baseline A vs. Pipeline B)."""

    video_id: str = Field(min_length=1)
    title: str | None = None
    transcript_sha256: str = Field(min_length=1)
    generator_model: str = Field(min_length=1)
    judge_model: str = Field(min_length=1)

    baseline_groundedness: float
    verified_groundedness: float
    groundedness_delta: float

    baseline_attribution: float
    verified_attribution: float
    attribution_delta: float

    baseline_unsupported_claim_rate: float
    verified_unsupported_claim_rate: float
    unsupported_claim_delta: float

    # Assertion-level: (unsupported + contradicted) / assertions, and the stricter rate that
    # also counts partially supported assertions. Default 0 for older reports.
    baseline_unsupported_assertion_rate: float = 0.0
    verified_unsupported_assertion_rate: float = 0.0
    unsupported_assertion_delta: float = 0.0
    baseline_not_fully_supported_assertion_rate: float = 0.0
    verified_not_fully_supported_assertion_rate: float = 0.0
    not_fully_supported_assertion_delta: float = 0.0
    baseline_total_assertions: int = 0
    verified_total_assertions: int = 0
    # Partial-credit citations: idea/claim assertions backed by their own cited passages.
    baseline_assertion_citation_accuracy: float = 0.0
    verified_assertion_citation_accuracy: float = 0.0
    assertion_citation_delta: float = 0.0

    # Quality gate: the three targets and at most one item still failing (flagged).
    baseline_passed_gate: bool
    verified_passed_gate: bool
    # Strict gate: the three targets and every item passing.
    baseline_passed_strict_gate: bool = False
    verified_passed_strict_gate: bool = False
    revision_count: int = Field(ge=0, le=1)

    fixed_item_ids: list[str] = Field(default_factory=list)
    regressed_item_ids: list[str] = Field(default_factory=list)
    flagged_item_ids: list[str] = Field(default_factory=list)

    compared_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


def compare_evaluations(
    *,
    video_id: str,
    title: str | None,
    transcript_sha256: str,
    generator_model: str,
    baseline: EvaluationReport,
    verified: EvaluationReport,
    revision_count: int,
    flagged_item_ids: list[str],
) -> ABComparisonReport:
    """Compute exact per-item fixes, regressions, and metric deltas between A and B."""
    base_failing = set(baseline.failing_item_ids)
    ver_failing = set(verified.failing_item_ids)

    fixed = sorted(base_failing - ver_failing)
    regressed = sorted(ver_failing - base_failing)
    # Recomputed from items so reports saved before these fields existed also work.
    base_am = compute_assertion_metrics(baseline.items)
    ver_am = compute_assertion_metrics(verified.items)
    base_gate, ver_gate = gate_status(baseline), gate_status(verified)

    return ABComparisonReport(
        video_id=video_id,
        title=title,
        transcript_sha256=transcript_sha256,
        generator_model=generator_model,
        judge_model=verified.judge_model,
        baseline_groundedness=baseline.groundedness,
        verified_groundedness=verified.groundedness,
        groundedness_delta=round(verified.groundedness - baseline.groundedness, 4),
        baseline_attribution=baseline.attribution_accuracy,
        verified_attribution=verified.attribution_accuracy,
        attribution_delta=round(
            verified.attribution_accuracy - baseline.attribution_accuracy, 4
        ),
        baseline_unsupported_claim_rate=baseline.unsupported_claim_rate,
        verified_unsupported_claim_rate=verified.unsupported_claim_rate,
        unsupported_claim_delta=round(
            verified.unsupported_claim_rate - baseline.unsupported_claim_rate, 4
        ),
        baseline_unsupported_assertion_rate=base_am.unsupported_assertion_rate,
        verified_unsupported_assertion_rate=ver_am.unsupported_assertion_rate,
        unsupported_assertion_delta=round(
            ver_am.unsupported_assertion_rate - base_am.unsupported_assertion_rate, 4
        ),
        baseline_not_fully_supported_assertion_rate=base_am.not_fully_supported_assertion_rate,
        verified_not_fully_supported_assertion_rate=ver_am.not_fully_supported_assertion_rate,
        not_fully_supported_assertion_delta=round(
            ver_am.not_fully_supported_assertion_rate
            - base_am.not_fully_supported_assertion_rate,
            4,
        ),
        baseline_total_assertions=base_am.total_assertions,
        verified_total_assertions=ver_am.total_assertions,
        baseline_assertion_citation_accuracy=base_am.assertion_citation_accuracy,
        verified_assertion_citation_accuracy=ver_am.assertion_citation_accuracy,
        assertion_citation_delta=round(
            ver_am.assertion_citation_accuracy - base_am.assertion_citation_accuracy, 4
        ),
        baseline_passed_gate=base_gate.passed,
        verified_passed_gate=ver_gate.passed,
        baseline_passed_strict_gate=base_gate.strict,
        verified_passed_strict_gate=ver_gate.strict,
        revision_count=revision_count,
        fixed_item_ids=fixed,
        regressed_item_ids=regressed,
        flagged_item_ids=sorted(flagged_item_ids),
    )


def flagged_item_ids(verified_state: dict) -> list[str]:
    """IDs flagged as uncertain in Pipeline B's final note, including the summary."""
    final_note = verified_state["final_note"]
    ids = [item.id for item in (*final_note.key_ideas, *final_note.claims) if item.flagged]
    was_flagged = any(
        entry.startswith("flag:") for entry in verified_state.get("audit_log") or []
    )
    evaluation = verified_state.get("evaluation")
    if was_flagged and evaluation is not None:
        summary_ev = next((it for it in evaluation.items if it.item_id == "summary"), None)
        if summary_ev is not None and summary_ev.needs_revision:
            ids.insert(0, "summary")
    return ids


def run_ab_comparison(
    pipeline: TattvaPipeline,
    transcript: Transcript,
    passages: list[Passage] | None = None,
) -> tuple[dict, dict, ABComparisonReport]:
    """Run Baseline A and Pipeline B on the exact same frozen transcript and draft."""
    baseline_state = pipeline.run_baseline_a(transcript, passages)
    verified_state = pipeline.run_pipeline_b(
        transcript,
        passages,
        initial_draft=baseline_state["draft"],
    )

    flagged_ids = flagged_item_ids(dict(verified_state))
    report = compare_evaluations(
        video_id=transcript.video_id,
        title=transcript.metadata.title,
        transcript_sha256=transcript.content_sha256,
        generator_model=pipeline.generator.llm_client.model,
        baseline=baseline_state["evaluation"],
        verified=verified_state["evaluation"],
        revision_count=verified_state["revision_count"],
        flagged_item_ids=flagged_ids,
    )
    return dict(baseline_state), dict(verified_state), report


def render_ab_summary_markdown(reports: list[ABComparisonReport]) -> str:
    """Render an A/B comparison table across one or more videos."""
    lines = [
        "# Tattva A/B Evaluation Summary (Baseline A vs. Pipeline B)",
        "",
        "| Video | Groundedness (A → B) | Attribution (A → B) "
        "| Citations per assertion (A → B) "
        "| Unsupported assertions (A → B) | Not fully supported (A → B) "
        "| Fixed | Regressed | Flagged | Gate (B) | Strict gate (B) |",
        "|---|---|---|---|---|---|---:|---:|---:|---|---|",
    ]
    for r in reports:
        gate = "PASS" if r.verified_passed_gate else "FLAGGED"
        strict = "PASS" if r.verified_passed_strict_gate else "FAIL"
        lines.append(
            f"| `{r.video_id}` | "
            f"{r.baseline_groundedness:.1%} → {r.verified_groundedness:.1%} "
            f"({r.groundedness_delta:+.1%}) | "
            f"{r.baseline_attribution:.1%} → {r.verified_attribution:.1%} "
            f"({r.attribution_delta:+.1%}) | "
            f"{r.baseline_assertion_citation_accuracy:.1%} → "
            f"{r.verified_assertion_citation_accuracy:.1%} | "
            f"{r.baseline_unsupported_assertion_rate:.1%} → "
            f"{r.verified_unsupported_assertion_rate:.1%} | "
            f"{r.baseline_not_fully_supported_assertion_rate:.1%} → "
            f"{r.verified_not_fully_supported_assertion_rate:.1%} | "
            f"{len(r.fixed_item_ids)} | {len(r.regressed_item_ids)} | "
            f"{len(r.flagged_item_ids)} | {gate} | {strict} |"
        )
    return "\n".join(lines) + "\n"
