"""Per-video A/B runner shared by ``tattva-run`` and ``tattva-benchmark``.

Writes Baseline A artifacts *before* Pipeline B starts, so a reviser or LLM error in
B never loses A's outputs, and records which stage failed for reliability reporting.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from tattva.evaluation.evaluator import JUDGE_PROMPT_VERSION
from tattva.gateway.models import Transcript
from tattva.indexing.models import Passage
from tattva.llm.client import is_fatal_llm_error
from tattva.llm.untrusted import find_injection_patterns
from tattva.notes.prompts import PROMPT_VERSION
from tattva.pipeline.benchmark import (
    ABComparisonReport,
    compare_evaluations,
    flagged_item_ids,
    render_ab_summary_markdown,
)
from tattva.pipeline.graph import TattvaPipeline, new_run_id

ArmName = Literal["baseline_a", "pipeline_b"]
ARM_SUFFIX: dict[ArmName, str] = {"baseline_a": "baseline_a", "pipeline_b": "verified"}


class VideoRunResult(BaseModel):
    """Outcome of one video's A/B run, including failures (for operational reliability)."""

    video_id: str
    status: Literal["completed", "baseline_only", "failed"]
    error_stage: str | None = None
    error: str | None = None
    run_id: str
    thread_id: str | None = None
    wall_clock_seconds: float = Field(ge=0)
    ab: ABComparisonReport | None = None
    # Account-level LLM failure (no credit, bad key): later videos would fail the same way.
    fatal: bool = False


def write_arm(out_dir: Path, transcript: Transcript, arm: ArmName, state: dict) -> dict[str, Any]:
    """Write one arm's note JSON, Markdown and evaluation; return its metadata record."""
    vid = transcript.video_id
    suffix = ARM_SUFFIX[arm]
    note_path = out_dir / f"{vid}.{suffix}.json"
    md_path = out_dir / f"{vid}.{suffix}.md"
    eval_path = out_dir / f"{vid}.{suffix}.eval.json"
    note_path.write_text(state["final_note"].model_dump_json(indent=2), encoding="utf-8")
    md_path.write_text(state["published_markdown"], encoding="utf-8")
    eval_path.write_text(state["evaluation"].model_dump_json(indent=2), encoding="utf-8")
    ev = state["evaluation"]
    record: dict[str, Any] = {
        "note_json": note_path.name,
        "eval_json": eval_path.name,
        "markdown": md_path.name,
        "evaluation_incomplete": ev.evaluation_incomplete,
        "scored_items_count": ev.scored_items_count,
        "expected_items": ev.expected_items,
        "failed_items_count": ev.failed_items_count,
        "passed_gate": ev.passed_gate,
        "passed_strict_gate": ev.passed_strict_gate,
        "injection_suspect_ids": state.get("injection_suspect_ids", []),
    }
    if arm == "pipeline_b":
        record["revision_count"] = state.get("revision_count", 0)
        record["thread_id"] = state.get("thread_id")
    return record


def scan_transcript_for_injection(transcript: Transcript) -> dict[str, Any]:
    """Warn-only scan of title, channel and captions for instruction-like phrases."""
    meta = transcript.metadata
    texts = [("title", meta.title or ""), ("channel", meta.channel or "")]
    texts += [(f"segment {seg.index} @ {seg.start:.0f}s", seg.text) for seg in transcript.segments]
    hits = find_injection_patterns(texts)
    return {"hits": len(hits), "examples": [h.model_dump() for h in hits[:5]]}


def write_run_metadata(
    out_dir: Path,
    *,
    transcript: Transcript,
    mode: str,
    detail: str,
    pipeline: TattvaPipeline,
    arms: dict[str, dict[str, Any]],
    incomplete: bool,
    chunking: dict[str, int] | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    cfg = pipeline.generator.section_config
    payload: dict[str, Any] = {
        "video_id": transcript.video_id,
        "transcript_sha256": transcript.content_sha256,
        "mode": mode,
        "detail": detail,
        "generator_model": pipeline.generator.llm_client.model,
        "judge_model": pipeline.evaluator.llm_client.model,
        # None means the model's own default effort was used.
        "generator_reasoning_effort": getattr(
            pipeline.generator.llm_client, "reasoning_effort", None
        ),
        "judge_reasoning_effort": getattr(pipeline.evaluator.llm_client, "reasoning_effort", None),
        "generator_prompt_version": PROMPT_VERSION,
        "judge_prompt_version": JUDGE_PROMPT_VERSION,
        "merge_settings": {
            "target_duration_seconds": cfg.target_duration_seconds,
            "synthesis_input_tokens": cfg.synthesis_input_tokens,
            "synthesis_output_tokens": cfg.synthesis_output_tokens,
            "max_items_per_section": cfg.max_items_per_section,
        },
        "chunking": chunking,
        # Pipeline B fixes incomplete citations without rewording (see citation_repair.py).
        "citation_repair": getattr(pipeline, "citation_repair", False),
        "revision_guard": getattr(pipeline, "revision_guard", False),
        "judge_settings": {
            "max_workers": pipeline.evaluator.max_workers,
            "max_transient_retries": pipeline.evaluator.max_transient_retries,
            "top_k": pipeline.retriever.top_k,
            "summary_max_passages": getattr(pipeline.retriever, "summary_max_passages", None),
            "summary_idea_max_passages": getattr(
                pipeline.retriever, "summary_idea_max_passages", None
            ),
        },
        "incomplete": incomplete,
        "arms": arms,
        # Prompt-injection guardrail: content is fenced in prompts; this scan only reports.
        "injection_scan": scan_transcript_for_injection(transcript),
    }
    if extra:
        payload.update(extra)
    (out_dir / f"{transcript.video_id}.run_metadata.json").write_text(
        json.dumps(payload, indent=2, default=str), encoding="utf-8"
    )


def run_video_ab(
    pipeline: TattvaPipeline,
    transcript: Transcript,
    passages: list[Passage],
    out_dir: Path,
    *,
    detail: str,
    chunking: dict[str, int] | None = None,
    run_id: str | None = None,
) -> VideoRunResult:
    """Run Baseline A (written immediately), then Pipeline B on A's draft, then compare.

    Never raises for pipeline errors: they are captured in the returned result and in
    ``<video_id>.run_metadata.json`` so a benchmark loop can continue.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    rid = run_id or new_run_id()
    started = time.perf_counter()
    scan = scan_transcript_for_injection(transcript)
    if scan["hits"]:
        print(
            f"WARNING {transcript.video_id}: {scan['hits']} instruction-like phrase(s) in the "
            "transcript (fenced as data; see injection_scan in run_metadata.json)",
            file=sys.stderr,
        )
    arms: dict[str, dict[str, Any]] = {}
    state_a: dict | None = None
    state_b: dict | None = None
    ab: ABComparisonReport | None = None
    stage = "baseline_a"
    error: str | None = None
    fatal = False

    try:
        state_a = dict(pipeline.run_baseline_a(transcript, passages))
        arms["baseline_a"] = write_arm(out_dir, transcript, "baseline_a", state_a)

        stage = "pipeline_b"
        state_b = dict(
            pipeline.run_pipeline_b(
                transcript, passages, initial_draft=state_a["draft"], run_id=rid
            )
        )
        arms["pipeline_b"] = write_arm(out_dir, transcript, "pipeline_b", state_b)

        stage = "compare"
        ab = compare_evaluations(
            video_id=transcript.video_id,
            title=transcript.metadata.title,
            transcript_sha256=transcript.content_sha256,
            generator_model=pipeline.generator.llm_client.model,
            baseline=state_a["evaluation"],
            verified=state_b["evaluation"],
            revision_count=state_b["revision_count"],
            flagged_item_ids=flagged_item_ids(state_b),
        )
        vid = transcript.video_id
        (out_dir / f"{vid}.ab_report.json").write_text(
            ab.model_dump_json(indent=2), encoding="utf-8"
        )
        (out_dir / f"{vid}.ab_summary.md").write_text(
            render_ab_summary_markdown([ab]), encoding="utf-8"
        )
        stage = "done"
    except Exception as exc:  # noqa: BLE001 - recorded, never swallowed silently
        error = f"{type(exc).__name__}: {exc}"
        fatal = is_fatal_llm_error(exc)

    if error is None:
        status: Literal["completed", "baseline_only", "failed"] = "completed"
    elif state_a is not None:
        status = "baseline_only"
    else:
        status = "failed"

    incomplete = error is not None or any(
        rec.get("evaluation_incomplete") for rec in arms.values()
    )
    result = VideoRunResult(
        video_id=transcript.video_id,
        status=status,
        error_stage=None if error is None else stage,
        error=error,
        run_id=rid,
        thread_id=(state_b or {}).get("thread_id"),
        wall_clock_seconds=round(time.perf_counter() - started, 2),
        ab=ab,
        fatal=fatal,
    )
    write_run_metadata(
        out_dir,
        transcript=transcript,
        mode="ab",
        detail=detail,
        pipeline=pipeline,
        arms=arms,
        incomplete=incomplete,
        chunking=chunking,
        extra={
            "run_id": rid,
            "langgraph_thread_id": result.thread_id,
            "status": result.status,
            "error_stage": result.error_stage,
            "error": result.error,
            "fatal_error": result.fatal,
            "wall_clock_seconds": result.wall_clock_seconds,
        },
    )
    return result
