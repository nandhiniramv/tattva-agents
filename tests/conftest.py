from __future__ import annotations

import pytest

from tattva.gateway.errors import ErrorCode, UnsupportedInputError, UpstreamError
from tattva.gateway.gateway import TranscriptGateway
from tattva.gateway.metadata import NullMetadataClient
from tattva.gateway.models import CaptionTrack


@pytest.fixture(autouse=True)
def _no_judge_retry_backoff(monkeypatch):
    """Keep offline tests fast: skip the real sleep between transient judge retries."""
    import tattva.evaluation.evaluator as evaluator_module

    monkeypatch.setattr(evaluator_module.time, "sleep", lambda _seconds: None)


def fixed_client_factory(client):
    """Stand-in for ``LiteLLMClient`` that always returns ``client`` (constructor or from_env)."""

    class _Factory:
        def __new__(cls, model=None, **_kwargs):
            return client

        @classmethod
        def from_env(cls, role="generator", model=None):
            return client

    return _Factory


EXAMPLE_URL = "https://youtu.be/i1tZN41VKcE?si=OWGYp9Lotz-r_gTp"
EXAMPLE_ID = "i1tZN41VKcE"


def track(code: str, generated: bool = False, name: str | None = None) -> CaptionTrack:
    return CaptionTrack(language_code=code, language=name or code, is_generated=generated)


class FakeBackend:
    """In-memory CaptionBackend. ``videos`` maps video_id -> {track: raw_segments} or Exception."""

    def __init__(self, videos: dict):
        self.videos = videos
        self.list_calls = 0
        self.fetch_calls = 0

    def list_tracks(self, video_id):
        self.list_calls += 1
        entry = self.videos.get(video_id)
        if entry is None:
            raise UnsupportedInputError(
                ErrorCode.VIDEO_UNAVAILABLE, "unavailable", video_id=video_id
            )
        if isinstance(entry, Exception):
            raise entry
        return list(entry.keys())

    def fetch_track(self, video_id, t):
        self.fetch_calls += 1
        return self.videos[video_id][t]


RAW_EN = [
    {"text": "Welcome to the talk &amp; thanks", "start": 0.0, "duration": 2.5},
    {"text": "today we cover\nretrieval", "start": 2.5, "duration": 3.0},
    {"text": "   ", "start": 5.5, "duration": 0.5},
    {"text": "[Music]", "start": 6.0, "duration": 1.0},
    {"text": "grounded generation matters", "start": 7.0, "duration": 4.0},
    {"text": "thanks for watching", "start": 61.2, "duration": 2.0},
]


@pytest.fixture
def raw_en():
    return [dict(r) for r in RAW_EN]


@pytest.fixture
def fake_backend(raw_en):
    return FakeBackend(
        {
            EXAMPLE_ID: {track("en", generated=True): raw_en, track("de"): raw_en},
            "manualEN001": {
                track("en", generated=True): raw_en,
                track("en-GB"): raw_en,
            },
            "germanOnly1": {track("de"): raw_en, track("fr", generated=True): raw_en},
            "noCaptions1": {},
            "disabled001": UnsupportedInputError(
                ErrorCode.CAPTIONS_DISABLED, "disabled", video_id="disabled001"
            ),
            "blocked0001": UpstreamError(
                ErrorCode.REQUEST_BLOCKED, "blocked", video_id="blocked0001"
            ),
            "emptyTrack1": {track("en"): [{"text": " ", "start": 0, "duration": 1}]},
        }
    )


@pytest.fixture
def gateway(fake_backend):
    return TranscriptGateway(fake_backend, metadata_client=NullMetadataClient(), cache=None)
