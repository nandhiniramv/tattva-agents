"""Typed state for the Component 6 LangGraph state machine."""

from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from tattva.evaluation.models import EvaluationReport, EvidenceBundle
from tattva.notes.models import StructuredNote
from tattva.publishing.gdrive import DrivePublishResult


class TattvaState(TypedDict, total=False):
    # Unique per run (see graph.build_thread_id); never reused across runs
    thread_id: str

    # Lightweight provenance & routing keys (no raw Transcript/Passage blobs in state)
    video_id: str
    transcript_sha256: str
    duration_seconds: float

    # Pipeline artifacts (overwrite semantics on current working objects)
    draft: StructuredNote
    evidence: EvidenceBundle
    evaluation: EvaluationReport
    revised_item_ids: list[str]
    final_note: StructuredNote
    published_markdown: str
    # Items citing passages with instruction-like text (warned in the note, not scored).
    injection_suspect_ids: list[str]
    gdrive_result: DrivePublishResult | None

    # The draft, evidence and evaluation before the single revision, kept so the
    # no-regression guard can put back any item the rewrite made worse.
    pre_revision_draft: StructuredNote
    pre_revision_evidence: EvidenceBundle
    pre_revision_evaluation: EvaluationReport

    # Accumulators with explicit reducers
    revision_count: Annotated[int, operator.add]
    audit_log: Annotated[list[str], operator.add]
