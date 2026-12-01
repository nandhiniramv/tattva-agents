"""Transcript gateway (C4 L3 component 1): English-caption check + frozen transcript."""

from tattva.gateway.cache import TranscriptCache
from tattva.gateway.errors import ErrorCode, GatewayError, UnsupportedInputError, UpstreamError
from tattva.gateway.gateway import TranscriptGateway, select_english_track
from tattva.gateway.models import (
    CaptionAvailability,
    CaptionTrack,
    Transcript,
    TranscriptSegment,
    VideoMetadata,
)
from tattva.gateway.url import extract_video_id, timestamp_url

__all__ = [
    "CaptionAvailability",
    "CaptionTrack",
    "ErrorCode",
    "GatewayError",
    "Transcript",
    "TranscriptCache",
    "TranscriptGateway",
    "TranscriptSegment",
    "UnsupportedInputError",
    "UpstreamError",
    "VideoMetadata",
    "extract_video_id",
    "select_english_track",
    "timestamp_url",
]
