"""Cost guardrail: refuse over-long videos before any LLM call, and estimate the run's size.

A 94-minute video was already the most expensive pilot. ``--max-minutes`` (default 120)
stops a 4-hour upload or a stray playlist from spending silently; ``--force`` overrides.
The estimate is an upper bound for planning (calls and tokens, no prices, since prices
change); real runs revise only failing items, so they usually use fewer calls.
"""

from __future__ import annotations

import math

from pydantic import BaseModel

from tattva.gateway.models import Transcript
from tattva.notes.prompts import NoteDetailLevel, resolve_note_budget

DEFAULT_MAX_MINUTES = 120.0
_SECTION_SECONDS = 300.0
_TOKENS_PER_WORD = 1.35
_PROMPT_OVERHEAD_TOKENS = 1500
_PASSAGE_TOKENS = 160
_SUMMARY_EVIDENCE_PASSAGES = 40


class RunLimitError(ValueError):
    """The video exceeds the configured length limit."""


class RunEstimate(BaseModel):
    video_id: str
    minutes: float
    sections: int
    note_items: int
    generator_calls: int
    judge_calls: int
    approx_input_tokens: int

    def line(self) -> str:
        return (
            f"{self.video_id}: {self.minutes:.0f} min · ≤{self.generator_calls} generator + "
            f"≤{self.judge_calls} judge calls · "
            f"~{self.approx_input_tokens / 1000:.0f}k input tokens"
        )


def estimate_ab_run(
    transcript: Transcript, *, detail: NoteDetailLevel = "standard", top_k: int = 5
) -> RunEstimate:
    """Upper-bound size of one Baseline A + Pipeline B run (one revision of every item)."""
    duration = transcript.duration_seconds
    sections = max(1, math.ceil(duration / _SECTION_SECONDS))
    merges = 1 + (math.ceil(sections / 4) if sections > 4 else 0)
    ideas, claims = resolve_note_budget(duration, detail)
    items = 1 + ideas + claims
    words = sum(len(s.text.split()) for s in transcript.segments)

    generator_calls = sections + merges + items  # sections, merges, revise each item once
    # Baseline A in full, Pipeline B's first pass in full, then every revised item again.
    judge_calls = 3 * items
    gen_tokens = words * _TOKENS_PER_WORD + generator_calls * _PROMPT_OVERHEAD_TOKENS
    judge_item = _PROMPT_OVERHEAD_TOKENS + (top_k + 2) * _PASSAGE_TOKENS
    judge_summary = _PROMPT_OVERHEAD_TOKENS + _SUMMARY_EVIDENCE_PASSAGES * _PASSAGE_TOKENS
    judge_tokens = 3 * ((items - 1) * judge_item + judge_summary)
    return RunEstimate(
        video_id=transcript.video_id,
        minutes=round(duration / 60.0, 1),
        sections=sections,
        note_items=items,
        generator_calls=generator_calls,
        judge_calls=judge_calls,
        approx_input_tokens=int(gen_tokens + judge_tokens),
    )


def check_length(
    transcript: Transcript, *, max_minutes: float | None, force: bool = False
) -> None:
    """Raise :class:`RunLimitError` when the video is longer than ``max_minutes``."""
    if force or max_minutes is None or max_minutes <= 0:
        return
    minutes = transcript.duration_seconds / 60.0
    if minutes > max_minutes:
        raise RunLimitError(
            f"{transcript.video_id} is {minutes:.0f} min, over the {max_minutes:.0f}-min limit; "
            "raise --max-minutes or pass --force to run it anyway."
        )
