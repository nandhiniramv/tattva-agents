"""Resolve any common YouTube URL form (or a bare video ID) to an 11-char video ID.

Supported inputs (with or without scheme, ``www.``, ``m.``, tracking params like
``si=`` / ``t=`` / ``list=``):

* https://youtu.be/<id>
* https://www.youtube.com/watch?v=<id>
* https://www.youtube.com/shorts/<id>
* https://www.youtube.com/embed/<id>, /v/<id>, /e/<id>, /live/<id>
* https://www.youtube-nocookie.com/embed/<id>
* https://music.youtube.com/watch?v=<id>
* <id>
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse

from tattva.gateway.errors import ErrorCode, UnsupportedInputError

VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")

_YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}
_SHORT_HOSTS = {"youtu.be", "www.youtu.be"}
_PATH_PREFIXES = ("shorts", "embed", "v", "e", "live")


def _invalid(raw: str) -> UnsupportedInputError:
    return UnsupportedInputError(
        ErrorCode.INVALID_URL,
        f"Could not find a YouTube video ID in {raw!r}. "
        "Provide a youtube.com / youtu.be video URL or an 11-character video ID.",
    )


def extract_video_id(url_or_id: str) -> str:
    """Return the 11-character YouTube video ID or raise ``UnsupportedInputError``."""
    raw = (url_or_id or "").strip()
    if not raw:
        raise _invalid(raw)

    if VIDEO_ID_RE.match(raw):
        return raw

    candidate = raw if "://" in raw else f"https://{raw}"
    parsed = urlparse(candidate)
    host = (parsed.hostname or "").lower()
    segments = [s for s in parsed.path.split("/") if s]

    video_id: str | None = None
    if host in _SHORT_HOSTS:
        video_id = segments[0] if segments else None
    elif host in _YOUTUBE_HOSTS:
        if segments[:1] == ["watch"] or not segments:
            video_id = (parse_qs(parsed.query).get("v") or [None])[0]
        elif len(segments) >= 2 and segments[0] in _PATH_PREFIXES:
            video_id = segments[1]
        elif segments[:1] == ["attribution_link"]:
            # /attribution_link?u=/watch%3Fv%3D<id>
            inner = (parse_qs(parsed.query).get("u") or [""])[0]
            video_id = (parse_qs(urlparse(inner).query).get("v") or [None])[0]

    if video_id and VIDEO_ID_RE.match(video_id):
        return video_id
    raise _invalid(raw)


def canonical_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"


def timestamp_url(video_id: str, seconds: float) -> str:
    """Deep link that opens the video at ``seconds`` (floored to whole seconds)."""
    return f"{canonical_url(video_id)}&t={max(0, int(seconds))}s"
