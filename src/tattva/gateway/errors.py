"""Gateway error taxonomy.

Every failure the gateway can produce maps to a stable ``ErrorCode`` so the
pipeline, the MCP tools and the benchmark failure analysis ("ingestion
failures") can count and report them consistently.
"""

from __future__ import annotations

from enum import StrEnum


class ErrorCode(StrEnum):
    INVALID_URL = "invalid_url"
    VIDEO_UNAVAILABLE = "video_unavailable"
    AGE_RESTRICTED = "age_restricted"
    CAPTIONS_DISABLED = "captions_disabled"
    NO_ENGLISH_CAPTIONS = "no_english_captions"
    EMPTY_TRANSCRIPT = "empty_transcript"
    INVALID_CAPTION_DATA = "invalid_caption_data"
    REQUEST_BLOCKED = "request_blocked"
    CAPTURE_BLOCKED = "capture_blocked"
    UPSTREAM_ERROR = "upstream_error"


# Errors that mean "this input is out of MVP scope" (user-facing, not retryable)
# versus "something went wrong talking to YouTube" (operational, maybe retryable).
USER_INPUT_ERRORS = frozenset(
    {
        ErrorCode.INVALID_URL,
        ErrorCode.VIDEO_UNAVAILABLE,
        ErrorCode.AGE_RESTRICTED,
        ErrorCode.CAPTIONS_DISABLED,
        ErrorCode.NO_ENGLISH_CAPTIONS,
        ErrorCode.EMPTY_TRANSCRIPT,
        ErrorCode.INVALID_CAPTION_DATA,
    }
)


SAVED_JSON_HINT = (
    "To continue without contacting YouTube, save the captions as JSON and run: "
    "tattva-gateway --from-json <captions.json> --url <youtube-url>"
)


class GatewayError(Exception):
    """Base class for all transcript-gateway failures."""

    def __init__(self, code: ErrorCode, message: str, *, video_id: str | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.video_id = video_id

    @property
    def retryable(self) -> bool:
        return self.code not in USER_INPUT_ERRORS

    def to_dict(self) -> dict:
        return {
            "code": self.code.value,
            "message": self.message,
            "video_id": self.video_id,
            "retryable": self.retryable,
        }


class UnsupportedInputError(GatewayError):
    """The URL / video is outside MVP scope (no accessible English captions, etc.)."""


class UpstreamError(GatewayError):
    """YouTube could not be reached or refused the request (IP block, rate limit...)."""
