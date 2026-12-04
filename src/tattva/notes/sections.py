"""Timestamp-ordered passage grouping and adaptive section splitting."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, Field, model_validator

from tattva.gateway.models import format_timestamp
from tattva.indexing.models import Passage


def estimate_tokens(text: str) -> int:
    """Conservative token count estimate (no external tokenizer required)."""
    if not text:
        return 0
    char_est = (len(text) + 3) // 4
    word_est = int(len(text.split()) * 1.35) + 1
    return max(1, char_est, word_est)


def format_passage_line(alias: str, passage: Passage) -> str:
    span = f"{format_timestamp(passage.start_seconds)}-{format_timestamp(passage.end_seconds)}"
    return f"[{alias} | {span}]\n{passage.text}"


class SectionConfig(BaseModel):
    """Configurable budgets for section-wise note generation and synthesis."""

    target_duration_seconds: float = Field(default=300.0, gt=0)
    context_window_tokens: int = Field(default=4096, ge=1024)
    prompt_overhead_tokens: int = Field(default=450, ge=0)
    section_output_tokens: int = Field(default=1024, ge=128)
    max_input_tokens: int | None = Field(default=None, ge=256)
    synthesis_input_tokens: int = Field(default=2600, ge=512)
    synthesis_output_tokens: int = Field(default=1800, ge=256)
    max_items_per_section: int = Field(default=5, ge=1, le=10)
    max_split_depth: int = Field(default=2, ge=0, le=5)

    @model_validator(mode="after")
    def _validate_budgets(self) -> SectionConfig:
        if self.effective_section_input_tokens < 200:
            raise ValueError(
                "Available section input token budget is too small; increase "
                "context_window_tokens or lower prompt_overhead_tokens / section_output_tokens."
            )
        return self

    @property
    def effective_section_input_tokens(self) -> int:
        reserved = (
            self.context_window_tokens - self.prompt_overhead_tokens - self.section_output_tokens
        )
        if self.max_input_tokens is not None:
            return min(self.max_input_tokens, reserved)
        return reserved


class PassageSection(BaseModel):
    """A contiguous, timestamp-ordered slice of indexed passages."""

    section_id: str = Field(min_length=1)
    start_seconds: float = Field(ge=0)
    end_seconds: float = Field(ge=0)
    passages: list[Passage] = Field(min_length=1)
    estimated_tokens: int = Field(ge=1)


def _passage_prompt_tokens(passage: Passage) -> int:
    return estimate_tokens(format_passage_line("P99", passage)) + 2


def group_passages_into_sections(
    passages: Sequence[Passage],
    config: SectionConfig | None = None,
) -> list[PassageSection]:
    """Group passages in timestamp order by ~5-minute windows and input token budget.

    Every input passage is assigned to exactly one section, preserving original
    passage IDs and timestamps.
    """
    if not passages:
        return []
    cfg = config or SectionConfig()
    budget = cfg.effective_section_input_tokens

    ordered = sorted(passages, key=lambda p: (p.start_seconds, p.segment_start_index, p.id))
    sections: list[PassageSection] = []

    current: list[Passage] = []
    current_tokens = 0
    current_start = 0.0

    def _flush() -> None:
        nonlocal current, current_tokens
        if not current:
            return
        idx = len(sections)
        sections.append(
            PassageSection(
                section_id=f"sec-{idx:02d}",
                start_seconds=current[0].start_seconds,
                end_seconds=max(p.end_seconds for p in current),
                passages=list(current),
                estimated_tokens=max(1, current_tokens),
            )
        )
        current = []
        current_tokens = 0

    for passage in ordered:
        p_tokens = _passage_prompt_tokens(passage)
        if not current:
            current = [passage]
            current_tokens = p_tokens
            current_start = passage.start_seconds
            continue

        would_exceed_duration = (passage.end_seconds - current_start) > cfg.target_duration_seconds
        would_exceed_tokens = (current_tokens + p_tokens) > budget

        if would_exceed_duration or would_exceed_tokens:
            _flush()
            current = [passage]
            current_tokens = p_tokens
            current_start = passage.start_seconds
        else:
            current.append(passage)
            current_tokens += p_tokens

    _flush()
    return sections


def split_section(section: PassageSection) -> tuple[PassageSection, PassageSection]:
    """Split a section with >=2 passages at its midpoint for retry recovery."""
    if len(section.passages) < 2:
        raise ValueError(f"Cannot split single-passage section {section.section_id!r}")
    mid = len(section.passages) // 2
    left_p = section.passages[:mid]
    right_p = section.passages[mid:]
    left = PassageSection(
        section_id=f"{section.section_id}a",
        start_seconds=left_p[0].start_seconds,
        end_seconds=max(p.end_seconds for p in left_p),
        passages=left_p,
        estimated_tokens=sum(_passage_prompt_tokens(p) for p in left_p),
    )
    right = PassageSection(
        section_id=f"{section.section_id}b",
        start_seconds=right_p[0].start_seconds,
        end_seconds=max(p.end_seconds for p in right_p),
        passages=right_p,
        estimated_tokens=sum(_passage_prompt_tokens(p) for p in right_p),
    )
    return left, right
