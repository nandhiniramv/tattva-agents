"""On-disk cache of frozen transcripts.

The design requires the transcript to be *frozen* for the A/B comparison, so
once a transcript is fetched it is written to ``<cache_dir>/<video_id>.json``
and re-used on every later run unless explicitly refreshed.
"""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import ValidationError

from tattva.gateway.models import Transcript

DEFAULT_CACHE_DIR = "data/cache/transcripts"


class TranscriptCache:
    def __init__(self, cache_dir: str | os.PathLike[str] = DEFAULT_CACHE_DIR):
        self.cache_dir = Path(cache_dir)

    def path_for(self, video_id: str) -> Path:
        return self.cache_dir / f"{video_id}.json"

    def has(self, video_id: str) -> bool:
        return self.path_for(video_id).is_file()

    def list_ids(self) -> list[str]:
        if not self.cache_dir.is_dir():
            return []
        return sorted(p.stem for p in self.cache_dir.glob("*.json"))

    def delete(self, video_id: str) -> bool:
        path = self.path_for(video_id)
        if not path.exists():
            return False
        path.unlink()
        return True

    def get(self, video_id: str) -> Transcript | None:
        path = self.path_for(video_id)
        if not path.exists():
            return None
        try:
            return Transcript.model_validate_json(path.read_text(encoding="utf-8"))
        except (ValidationError, ValueError):
            # Corrupt or old-schema cache entry: treat as a miss.
            return None

    def put(self, transcript: Transcript) -> Path:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        path = self.path_for(transcript.video_id)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(transcript.model_dump_json(indent=2), encoding="utf-8")
        tmp.replace(path)
        return path
