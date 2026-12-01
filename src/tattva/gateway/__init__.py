"""Transcript gateway (C4 L3 component 1): English-caption check + frozen transcript."""

from tattva.gateway.cache import DEFAULT_CACHE_DIR, TranscriptCache
from tattva.gateway.caption_saver import (
    capture_youtube_captions_playwright,
    save_captions,
    select_english_label,
)
from tattva.gateway.errors import (
    SAVED_JSON_HINT,
    ErrorCode,
    GatewayError,
    UnsupportedInputError,
    UpstreamError,
)
from tattva.gateway.gateway import TranscriptGateway, select_english_track
from tattva.gateway.models import (
    CaptionAvailability,
    CaptionTrack,
    Transcript,
    TranscriptSegment,
    VideoMetadata,
)
from tattva.gateway.parser import build_segments, parse_timestamp_seconds, parse_transcript
from tattva.gateway.url import extract_video_id, timestamp_url

__all__ = [
    "CaptionAvailability",
    "CaptionTrack",
    "DEFAULT_CACHE_DIR",
    "ErrorCode",
    "GatewayError",
    "SAVED_JSON_HINT",
    "Transcript",
    "TranscriptCache",
    "TranscriptGateway",
    "TranscriptSegment",
    "UnsupportedInputError",
    "UpstreamError",
    "VideoMetadata",
    "build_segments",
    "capture_youtube_captions_playwright",
    "extract_video_id",
    "parse_timestamp_seconds",
    "parse_transcript",
    "save_captions",
    "select_english_label",
    "select_english_track",
    "timestamp_url",
]
