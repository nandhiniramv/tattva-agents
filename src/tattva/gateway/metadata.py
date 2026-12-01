"""Lightweight video metadata via YouTube's public oEmbed endpoint (no API key)."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Protocol

from tattva.gateway.models import VideoMetadata
from tattva.gateway.url import canonical_url

OEMBED_ENDPOINT = "https://www.youtube.com/oembed"


class MetadataClient(Protocol):
    def get(self, video_id: str) -> VideoMetadata: ...


class OEmbedMetadataClient:
    def __init__(self, timeout: float = 10.0):
        self.timeout = timeout

    def get(self, video_id: str) -> VideoMetadata:
        """Return title/channel. Never raises: metadata is nice-to-have, not required."""
        query = urllib.parse.urlencode({"url": canonical_url(video_id), "format": "json"})
        try:
            with urllib.request.urlopen(  # noqa: S310 - fixed https endpoint
                f"{OEMBED_ENDPOINT}?{query}", timeout=self.timeout
            ) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
            return VideoMetadata(video_id=video_id)
        return VideoMetadata(
            video_id=video_id,
            title=data.get("title"),
            channel=data.get("author_name"),
            channel_url=data.get("author_url"),
            thumbnail_url=data.get("thumbnail_url"),
        )


class NullMetadataClient:
    def get(self, video_id: str) -> VideoMetadata:
        return VideoMetadata(video_id=video_id)
