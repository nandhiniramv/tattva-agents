"""On-disk checkpoint store for validated section notes.

Checkpoints are scoped by a deterministic fingerprint of
``(video_id, transcript_sha256, model_name, prompt_version, section_settings)``
so reruns reuse completed sections automatically and never mix incompatible runs.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from tattva.notes.models import SectionNote
from tattva.notes.sections import SectionConfig

DEFAULT_CHECKPOINT_DIR = "data/cache/note_checkpoints"


class _CheckpointEnvelope(BaseModel):
    section_id: str
    passage_ids: list[str]
    notes: list[SectionNote]


def compute_run_fingerprint(
    *,
    video_id: str,
    transcript_sha256: str,
    model_name: str,
    prompt_version: str,
    config: SectionConfig,
) -> str:
    payload: dict[str, Any] = {
        "video_id": video_id,
        "transcript_sha256": transcript_sha256,
        "model_name": model_name,
        "prompt_version": prompt_version,
        "section_settings": {
            "target_duration_seconds": config.target_duration_seconds,
            "context_window_tokens": config.context_window_tokens,
            "prompt_overhead_tokens": config.prompt_overhead_tokens,
            "section_output_tokens": config.section_output_tokens,
            "max_input_tokens": config.max_input_tokens,
            "max_items_per_section": config.max_items_per_section,
            "max_split_depth": config.max_split_depth,
        },
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


class SectionCheckpointStore:
    """Atomic JSON checkpoint store for per-section notes."""

    def __init__(self, base_dir: str | os.PathLike[str] = DEFAULT_CHECKPOINT_DIR):
        self.base_dir = Path(base_dir)

    def run_dir(self, video_id: str, fingerprint: str) -> Path:
        return self.base_dir / video_id / fingerprint

    def path_for(self, video_id: str, fingerprint: str, section_id: str) -> Path:
        return self.run_dir(video_id, fingerprint) / f"{section_id}.json"

    def get(
        self,
        video_id: str,
        fingerprint: str,
        section_id: str,
        *,
        expected_passage_ids: list[str],
    ) -> list[SectionNote] | None:
        path = self.path_for(video_id, fingerprint, section_id)
        if not path.is_file():
            return None
        try:
            env = _CheckpointEnvelope.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, ValidationError, ValueError):
            return None
        if env.passage_ids != expected_passage_ids:
            return None
        return env.notes

    def put(
        self,
        video_id: str,
        fingerprint: str,
        section_id: str,
        *,
        passage_ids: list[str],
        notes: list[SectionNote],
    ) -> Path:
        path = self.path_for(video_id, fingerprint, section_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        env = _CheckpointEnvelope(
            section_id=section_id,
            passage_ids=passage_ids,
            notes=notes,
        )
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(env.model_dump_json(indent=2), encoding="utf-8")
        tmp.replace(path)
        return path
