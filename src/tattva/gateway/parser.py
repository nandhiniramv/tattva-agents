"""Shared transcript parser & JSON contract validator.

Every transcript entering Tattva — from the local cache, from Playwright caption
capture, from ``youtube-transcript-api``, or from a user-supplied saved caption
JSON file — is validated through ``parse_transcript`` into the same Pydantic
``Transcript`` contract with timestamps in seconds.
"""

from __future__ import annotations

import html
import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from tattva.gateway.errors import (
    SAVED_JSON_HINT,
    ErrorCode,
    UnsupportedInputError,
)
from tattva.gateway.models import CaptionTrack, Transcript, TranscriptSegment, VideoMetadata
from tattva.gateway.url import canonical_url, extract_video_id

_WS_RE = re.compile(r"\s+")
_TIMESTAMP_RE = re.compile(r"^(?:(\d+):)?(\d{1,2}):(\d{2})(?:\.(\d+))?$")


def clean_text(text: str) -> str:
    return _WS_RE.sub(" ", html.unescape(text)).strip()


def parse_timestamp_seconds(value: int | float | str) -> float:
    """Convert a timestamp (numeric seconds or ``MM:SS`` / ``HH:MM:SS``) to seconds."""
    if isinstance(value, bool):
        raise ValueError(f"Invalid timestamp: {value!r}")
    if isinstance(value, (int, float)):
        secs = float(value)
        if secs < 0:
            raise ValueError(f"Timestamp must be non-negative, got {secs}")
        return round(secs, 3)
    if isinstance(value, str):
        raw = value.strip()
        try:
            secs = float(raw)
            if secs < 0:
                raise ValueError(f"Timestamp must be non-negative, got {secs}")
            return round(secs, 3)
        except ValueError:
            pass
        match = _TIMESTAMP_RE.match(raw)
        if not match:
            raise ValueError(f"Unrecognized timestamp format: {value!r}")
        hours = int(match.group(1) or 0)
        minutes = int(match.group(2))
        seconds = int(match.group(3))
        frac = float(f"0.{match.group(4)}") if match.group(4) else 0.0
        if minutes >= 60 or seconds >= 60:
            raise ValueError(f"Out-of-range timestamp component: {value!r}")
        return round(hours * 3600 + minutes * 60 + seconds + frac, 3)
    raise ValueError(f"Unsupported timestamp type: {type(value).__name__}")


def build_segments(raw: Iterable[Mapping[str, Any]]) -> list[TranscriptSegment]:
    """Normalize raw caption items into contiguous, sorted ``TranscriptSegment``s.

    Accepts ``start`` in seconds (float/int) or display format (``MM:SS`` / ``HH:MM:SS``).
    If ``duration`` is omitted, infers it from the gap to the next segment's ``start``.
    """
    parsed: list[tuple[float, float | None, str]] = []
    for item in raw:
        if not isinstance(item, Mapping):
            raise ValueError(f"Each segment must be a mapping, got {type(item).__name__}")
        if "text" not in item:
            raise ValueError("Segment is missing required 'text' field")
        start_val = item.get("start", item.get("timestamp"))
        if start_val is None:
            raise ValueError("Segment is missing required 'start' (or 'timestamp') field")
        start = parse_timestamp_seconds(start_val)
        duration_val = item.get("duration")
        duration = (
            None
            if duration_val is None
            else max(0.0, round(parse_timestamp_seconds(duration_val), 3))
        )
        text = clean_text(str(item["text"]))
        if text:
            parsed.append((start, duration, text))

    parsed.sort(key=lambda c: c[0])
    segments: list[TranscriptSegment] = []
    for i, (start, duration, text) in enumerate(parsed):
        if duration is None:
            next_start = parsed[i + 1][0] if i + 1 < len(parsed) else start
            duration = round(max(0.0, next_start - start), 3)
        segments.append(
            TranscriptSegment(index=i, start=round(start, 3), duration=duration, text=text)
        )
    return segments


def _resolve_video_identity(
    data: Mapping[str, Any], source_url_or_id: str | None
) -> tuple[str, str]:
    embedded_id = data.get("video_id")
    embedded_url = data.get("source_url") or data.get("url") or data.get("canonical_url")

    video_id: str | None = None
    if isinstance(embedded_id, str) and embedded_id.strip():
        video_id = extract_video_id(embedded_id)
    elif isinstance(embedded_url, str) and embedded_url.strip():
        video_id = extract_video_id(embedded_url)

    if source_url_or_id is not None and source_url_or_id.strip():
        supplied_id = extract_video_id(source_url_or_id)
        if video_id is not None and video_id != supplied_id:
            raise UnsupportedInputError(
                ErrorCode.INVALID_CAPTION_DATA,
                f"Supplied video ID ({supplied_id}) does not match JSON video_id ({video_id}).",
                video_id=supplied_id,
            )
        video_id = supplied_id

    if video_id is None:
        raise UnsupportedInputError(
            ErrorCode.INVALID_URL,
            "Saved caption JSON does not contain a YouTube video_id or source_url. "
            f"Pass the video URL or ID separately (--url <youtube-url>). {SAVED_JSON_HINT}",
        )

    source_url = (
        source_url_or_id.strip()
        if source_url_or_id and source_url_or_id.strip()
        else (
            embedded_url.strip()
            if isinstance(embedded_url, str) and embedded_url.strip()
            else canonical_url(video_id)
        )
    )
    return video_id, source_url


def parse_transcript(
    payload: Transcript | Mapping[str, Any] | list[Mapping[str, Any]] | str | bytes | Path,
    *,
    source_url_or_id: str | None = None,
) -> Transcript:
    """Validate and parse any supported caption payload into a ``Transcript``.

    Accepts:
    * An existing ``Transcript`` (re-validated against the Pydantic contract).
    * A ``Path`` to a saved caption JSON file.
    * Raw JSON ``str`` / ``bytes``.
    * A ``dict`` (full ``Transcript`` schema or simplified ``{"segments": [...]}``).
    * A bare ``list`` of segment dicts (requires ``source_url_or_id``).
    """
    if isinstance(payload, Transcript):
        return Transcript.model_validate(payload)

    raw_data: Any = payload
    if isinstance(payload, Path):
        try:
            raw_data = json.loads(payload.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise UnsupportedInputError(
                ErrorCode.INVALID_CAPTION_DATA,
                f"Failed to read saved caption JSON from {payload}: {exc}. {SAVED_JSON_HINT}",
            ) from exc
    elif isinstance(payload, (str, bytes)):
        try:
            raw_data = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise UnsupportedInputError(
                ErrorCode.INVALID_CAPTION_DATA,
                f"Invalid caption JSON: {exc}. {SAVED_JSON_HINT}",
            ) from exc

    if isinstance(raw_data, list):
        data: dict[str, Any] = {"segments": raw_data}
    elif isinstance(raw_data, Mapping):
        data = dict(raw_data)
    else:
        raise UnsupportedInputError(
            ErrorCode.INVALID_CAPTION_DATA,
            f"Caption JSON must be an object or list of segments, got {type(raw_data).__name__}. "
            f"{SAVED_JSON_HINT}",
        )

    video_id, source_url = _resolve_video_identity(data, source_url_or_id)

    # Fast path: already a frozen Transcript JSON (has schema_version + indexed segments)
    if "schema_version" in data and {"metadata", "track", "segments"}.issubset(data.keys()):
        candidate = dict(data)
        candidate.setdefault("video_id", video_id)
        candidate.setdefault("source_url", source_url)
        try:
            return Transcript.model_validate(candidate)
        except ValidationError as exc:
            raise UnsupportedInputError(
                ErrorCode.INVALID_CAPTION_DATA,
                f"Caption JSON failed Transcript contract validation: {exc}. {SAVED_JSON_HINT}",
                video_id=video_id,
            ) from exc

    raw_segments = data.get("segments", data.get("captions"))
    if not isinstance(raw_segments, list):
        raise UnsupportedInputError(
            ErrorCode.INVALID_CAPTION_DATA,
            f"Caption JSON must include a 'segments' (or 'captions') list. {SAVED_JSON_HINT}",
            video_id=video_id,
        )

    try:
        segments = build_segments(raw_segments)
    except (ValueError, TypeError) as exc:
        raise UnsupportedInputError(
            ErrorCode.INVALID_CAPTION_DATA,
            f"Caption segments failed validation: {exc}. {SAVED_JSON_HINT}",
            video_id=video_id,
        ) from exc

    if not segments:
        raise UnsupportedInputError(
            ErrorCode.EMPTY_TRANSCRIPT,
            f"Caption JSON contains no non-empty segments. {SAVED_JSON_HINT}",
            video_id=video_id,
        )

    raw_track = data.get("track")
    if isinstance(raw_track, Mapping):
        try:
            track = CaptionTrack.model_validate(raw_track)
        except ValidationError as exc:
            raise UnsupportedInputError(
                ErrorCode.INVALID_CAPTION_DATA,
                f"Invalid caption track metadata: {exc}. {SAVED_JSON_HINT}",
                video_id=video_id,
            ) from exc
    else:
        lang_code = str(data.get("language_code", "en"))
        track = CaptionTrack(
            language_code=lang_code,
            language=str(data.get("language", "English")),
            is_generated=bool(data.get("is_generated", False)),
            is_translatable=bool(data.get("is_translatable", False)),
        )

    raw_meta = data.get("metadata")
    if isinstance(raw_meta, Mapping):
        meta_dict = dict(raw_meta)
        meta_dict["video_id"] = video_id
        metadata = VideoMetadata.model_validate(meta_dict)
    else:
        metadata = VideoMetadata(
            video_id=video_id,
            title=data.get("title"),
            channel=data.get("channel"),
            channel_url=data.get("channel_url"),
            thumbnail_url=data.get("thumbnail_url"),
        )

    try:
        return Transcript(
            video_id=video_id,
            source_url=source_url,
            metadata=metadata,
            track=track,
            segments=segments,
        )
    except ValidationError as exc:
        raise UnsupportedInputError(
            ErrorCode.INVALID_CAPTION_DATA,
            f"Caption JSON failed Transcript contract validation: {exc}. {SAVED_JSON_HINT}",
            video_id=video_id,
        ) from exc
