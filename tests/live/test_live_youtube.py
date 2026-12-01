"""Live tests against real YouTube. Run explicitly with: ``pytest -m live``."""

import pytest

from tattva.gateway import TranscriptGateway

pytestmark = pytest.mark.live

EXAMPLE_URL = "https://youtu.be/i1tZN41VKcE?si=OWGYp9Lotz-r_gTp"


def test_example_video_has_english_captions():
    r = TranscriptGateway().check_captions(EXAMPLE_URL)
    assert r.supported, r.message


def test_example_video_transcript():
    t = TranscriptGateway().fetch(EXAMPLE_URL)
    assert t.video_id == "i1tZN41VKcE"
    assert t.track.is_english
    assert len(t.segments) > 10
    assert t.metadata.title
