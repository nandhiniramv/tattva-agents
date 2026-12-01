"""Caption backends: the only code that talks to YouTube for captions.

The gateway depends on the small ``CaptionBackend`` protocol so tests can use a
fake, and so a second source (e.g. yt-dlp, or the YouTube Data API for videos
you own) can be added later without touching the gateway logic.
"""

from __future__ import annotations

import os
from typing import Any, Protocol, TypedDict

from tattva.gateway.errors import ErrorCode, UnsupportedInputError, UpstreamError
from tattva.gateway.models import CaptionTrack


class RawSegment(TypedDict):
    text: str
    start: float
    duration: float


class CaptionBackend(Protocol):
    def list_tracks(self, video_id: str) -> list[CaptionTrack]: ...

    def fetch_track(self, video_id: str, track: CaptionTrack) -> list[RawSegment]: ...


def proxy_config_from_env() -> Any | None:
    """Build a youtube-transcript-api proxy config from environment variables, if any."""
    from youtube_transcript_api.proxies import GenericProxyConfig, WebshareProxyConfig

    ws_user = os.getenv("WEBSHARE_PROXY_USERNAME")
    ws_pass = os.getenv("WEBSHARE_PROXY_PASSWORD")
    if ws_user and ws_pass:
        return WebshareProxyConfig(proxy_username=ws_user, proxy_password=ws_pass)

    http_proxy = os.getenv("TATTVA_HTTP_PROXY")
    https_proxy = os.getenv("TATTVA_HTTPS_PROXY")
    if http_proxy or https_proxy:
        return GenericProxyConfig(http_url=http_proxy or None, https_url=https_proxy or None)
    return None


class YouTubeTranscriptApiBackend:
    """Backend built on the ``youtube-transcript-api`` package (no API key needed).

    Note: the official YouTube Data API ``captions.download`` endpoint only works
    for videos owned by the authenticated account, so it cannot serve arbitrary
    public videos. This package reads the same caption tracks the web player uses.
    """

    def __init__(self, proxy_config: Any | None = None, *, use_env_proxy: bool = True):
        from youtube_transcript_api import YouTubeTranscriptApi

        if proxy_config is None and use_env_proxy:
            proxy_config = proxy_config_from_env()
        self._api = YouTubeTranscriptApi(proxy_config=proxy_config)
        # The listing call is the expensive one; keep the last result so that
        # list_tracks() followed by fetch_track() makes one listing request.
        self._last_list: tuple[str, Any] | None = None

    # -- protocol -------------------------------------------------------------
    def list_tracks(self, video_id: str) -> list[CaptionTrack]:
        transcript_list = self._list(video_id)
        return [
            CaptionTrack(
                language_code=t.language_code,
                language=t.language,
                is_generated=t.is_generated,
                is_translatable=t.is_translatable,
            )
            for t in transcript_list
        ]

    def fetch_track(self, video_id: str, track: CaptionTrack) -> list[RawSegment]:
        transcript_list = self._list(video_id)
        try:
            if track.is_generated:
                transcript = transcript_list.find_generated_transcript([track.language_code])
            else:
                transcript = transcript_list.find_manually_created_transcript(
                    [track.language_code]
                )
            fetched = transcript.fetch()
        except Exception as exc:  # noqa: BLE001 - mapped below
            raise self._map_error(exc, video_id) from exc
        return [
            RawSegment(text=s.text, start=float(s.start), duration=float(s.duration))
            for s in fetched
        ]

    # -- internals ------------------------------------------------------------
    def _list(self, video_id: str) -> Any:
        if self._last_list and self._last_list[0] == video_id:
            return self._last_list[1]
        try:
            transcript_list = self._api.list(video_id)
        except Exception as exc:  # noqa: BLE001 - mapped below
            raise self._map_error(exc, video_id) from exc
        self._last_list = (video_id, transcript_list)
        return transcript_list

    @staticmethod
    def _map_error(exc: Exception, video_id: str) -> Exception:
        import youtube_transcript_api as yta

        def is_a(name: str) -> bool:
            cls = getattr(yta, name, None)
            return isinstance(cls, type) and isinstance(exc, cls)

        detail = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__

        if is_a("InvalidVideoId"):
            return UnsupportedInputError(
                ErrorCode.INVALID_URL, "Invalid YouTube video ID.", video_id=video_id
            )
        if is_a("AgeRestricted"):
            return UnsupportedInputError(
                ErrorCode.AGE_RESTRICTED,
                "This video is age-restricted; its captions cannot be accessed.",
                video_id=video_id,
            )
        if is_a("VideoUnavailable") or is_a("VideoUnplayable"):
            return UnsupportedInputError(
                ErrorCode.VIDEO_UNAVAILABLE,
                "This video is unavailable (private, removed or region-locked).",
                video_id=video_id,
            )
        if is_a("TranscriptsDisabled"):
            return UnsupportedInputError(
                ErrorCode.CAPTIONS_DISABLED,
                "Captions are disabled for this video.",
                video_id=video_id,
            )
        if is_a("NoTranscriptFound"):
            return UnsupportedInputError(
                ErrorCode.NO_ENGLISH_CAPTIONS,
                "No English caption track was found for this video.",
                video_id=video_id,
            )
        if is_a("RequestBlocked") or is_a("IpBlocked") or is_a("TooManyRequests"):
            return UpstreamError(
                ErrorCode.REQUEST_BLOCKED,
                "YouTube blocked the request from this IP. Configure a proxy "
                "(see .env.example) or retry from a residential network.",
                video_id=video_id,
            )
        return UpstreamError(
            ErrorCode.UPSTREAM_ERROR,
            f"Failed to retrieve captions from YouTube: {detail}",
            video_id=video_id,
        )
