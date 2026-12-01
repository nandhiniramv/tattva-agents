import pytest
from pydantic import ValidationError

from conftest import EXAMPLE_ID, EXAMPLE_URL, track
from tattva.gateway.cache import TranscriptCache
from tattva.gateway.errors import ErrorCode, UnsupportedInputError, UpstreamError
from tattva.gateway.gateway import TranscriptGateway, build_segments, select_english_track
from tattva.gateway.metadata import NullMetadataClient
from tattva.gateway.models import Transcript, TranscriptSegment, VideoMetadata, is_english

# ---------------------------------------------------------------- language policy


@pytest.mark.parametrize("code", ["en", "EN", "en-US", "en-GB", "en_IN", "en-orig"])
def test_is_english_true(code):
    assert is_english(code)


@pytest.mark.parametrize("code", ["de", "es-419", "eng", "fr-CA", ""])
def test_is_english_false(code):
    assert not is_english(code)


def test_manual_preferred_over_generated():
    chosen = select_english_track([track("en", True), track("en-GB"), track("de")])
    assert chosen == track("en-GB")


def test_preferred_code_order():
    chosen = select_english_track([track("en-IN"), track("en-GB"), track("en")])
    assert chosen.language_code == "en"


def test_generated_used_when_only_option():
    assert select_english_track([track("en", True), track("de")]) == track("en", True)


def test_generated_rejected_when_disallowed():
    assert select_english_track([track("en", True)], allow_generated=False) is None


def test_no_english_returns_none():
    assert select_english_track([track("de"), track("fr", True)]) is None


# ---------------------------------------------------------------- normalisation


def test_build_segments_cleans_and_reindexes(raw_en):
    segs = build_segments(raw_en)
    assert [s.index for s in segs] == list(range(len(segs)))
    assert segs[0].text == "Welcome to the talk & thanks"
    assert segs[1].text == "today we cover retrieval"
    assert all(s.text.strip() for s in segs)  # blank cue dropped
    assert len(segs) == len(raw_en) - 1


def test_build_segments_sorts_out_of_order():
    segs = build_segments(
        [
            {"text": "b", "start": 5, "duration": 1},
            {"text": "a", "start": 1, "duration": 1},
        ]
    )
    assert [s.text for s in segs] == ["a", "b"]


# ---------------------------------------------------------------- check_captions


def test_check_supported_example(gateway):
    r = gateway.check_captions(EXAMPLE_URL)
    assert r.supported
    assert r.video_id == EXAMPLE_ID
    assert r.selected_track.language_code == "en"
    assert "auto-generated" in r.message


@pytest.mark.parametrize(
    ("url", "code"),
    [
        ("https://vimeo.com/1", ErrorCode.INVALID_URL),
        ("germanOnly1", ErrorCode.NO_ENGLISH_CAPTIONS),
        ("noCaptions1", ErrorCode.CAPTIONS_DISABLED),
        ("disabled001", ErrorCode.CAPTIONS_DISABLED),
        ("missingVid1", ErrorCode.VIDEO_UNAVAILABLE),
        ("blocked0001", ErrorCode.REQUEST_BLOCKED),
    ],
)
def test_check_unsupported_never_raises(gateway, url, code):
    r = gateway.check_captions(url)
    assert not r.supported
    assert r.error_code == code.value
    assert r.message


def test_non_english_message_lists_found_languages(gateway):
    r = gateway.check_captions("germanOnly1")
    assert "de" in r.message and "fr" in r.message


# ---------------------------------------------------------------- fetch


def test_fetch_example(gateway):
    t = gateway.fetch(EXAMPLE_URL)
    assert isinstance(t, Transcript)
    assert t.video_id == EXAMPLE_ID
    assert t.source_url == EXAMPLE_URL
    assert t.track.is_english
    assert t.canonical_url == f"https://www.youtube.com/watch?v={EXAMPLE_ID}"
    assert t.segment_url(t.segments[-1]).endswith("&t=61s")
    assert t.duration_seconds == pytest.approx(63.2)
    assert len(t.content_sha256) == 64


def test_fetch_prefers_manual_track(gateway):
    assert gateway.fetch("manualEN001").track == track("en-GB")


def test_fetch_raises_for_non_english(gateway):
    with pytest.raises(UnsupportedInputError) as exc:
        gateway.fetch("germanOnly1")
    assert exc.value.code is ErrorCode.NO_ENGLISH_CAPTIONS
    assert not exc.value.retryable


def test_fetch_raises_upstream_for_blocked(gateway):
    with pytest.raises(UpstreamError) as exc:
        gateway.fetch("blocked0001")
    assert exc.value.retryable


def test_fetch_empty_track(gateway):
    with pytest.raises(UnsupportedInputError) as exc:
        gateway.fetch("emptyTrack1")
    assert exc.value.code is ErrorCode.EMPTY_TRANSCRIPT


def test_generated_disabled_by_config(fake_backend):
    gw = TranscriptGateway(
        fake_backend, metadata_client=NullMetadataClient(), cache=None, allow_generated=False
    )
    with pytest.raises(UnsupportedInputError) as exc:
        gw.fetch(EXAMPLE_URL)
    assert "TATTVA_ALLOW_GENERATED" in exc.value.message


def test_window(gateway):
    t = gateway.fetch(EXAMPLE_URL)
    texts = [s.text for s in t.window(3, 6.5)]
    assert texts == ["today we cover retrieval", "[Music]"]


# ---------------------------------------------------------------- cache / freezing


def test_cache_freezes_transcript(fake_backend, tmp_path):
    cache = TranscriptCache(tmp_path)
    gw = TranscriptGateway(fake_backend, metadata_client=NullMetadataClient(), cache=cache)
    first = gw.fetch(EXAMPLE_URL)
    assert cache.has(EXAMPLE_ID)
    assert cache.list_ids() == [EXAMPLE_ID]
    list_calls = fake_backend.list_calls
    fetch_calls = fake_backend.fetch_calls

    # Same video via a different URL form or bare ID never hits YouTube again
    second = gw.fetch(f"https://www.youtube.com/watch?v={EXAMPLE_ID}")
    third = gw.fetch(EXAMPLE_ID)
    assert fake_backend.list_calls == list_calls
    assert fake_backend.fetch_calls == fetch_calls
    assert second.content_sha256 == first.content_sha256 == third.content_sha256
    assert second.segments == first.segments

    # check_captions also uses the local cache instead of hitting YouTube
    check = gw.check_captions(EXAMPLE_URL)
    assert check.supported
    assert "cached" in check.message
    assert fake_backend.list_calls == list_calls

    gw.fetch(EXAMPLE_URL, refresh=True)
    assert fake_backend.fetch_calls == fetch_calls + 1

    assert cache.delete(EXAMPLE_ID) is True
    assert cache.delete(EXAMPLE_ID) is False
    assert not cache.has(EXAMPLE_ID)


def test_default_gateway_caches_locally(fake_backend, tmp_path, monkeypatch):
    monkeypatch.setenv("TATTVA_CACHE_DIR", str(tmp_path))
    gw = TranscriptGateway(fake_backend, metadata_client=NullMetadataClient())
    assert gw.cache is not None
    gw.fetch(EXAMPLE_URL)
    gw.fetch(EXAMPLE_URL)
    assert fake_backend.list_calls == 1
    assert fake_backend.fetch_calls == 1


def test_metadata_uses_local_cache(fake_backend, tmp_path):
    class CountingMetadataClient:
        def __init__(self):
            self.calls = 0

        def get(self, video_id):
            self.calls += 1
            return VideoMetadata(video_id=video_id, title="Cached Title")

    meta_client = CountingMetadataClient()
    gw = TranscriptGateway(
        fake_backend, metadata_client=meta_client, cache=TranscriptCache(tmp_path)
    )
    gw.fetch(EXAMPLE_URL)
    assert meta_client.calls == 1

    meta = gw.get_metadata(EXAMPLE_URL)
    assert meta.title == "Cached Title"
    assert meta_client.calls == 1  # served from cache, no duplicate oEmbed call


def test_corrupt_cache_is_a_miss(tmp_path):
    cache = TranscriptCache(tmp_path)
    cache.path_for(EXAMPLE_ID).write_text("{not json")
    assert cache.get(EXAMPLE_ID) is None


# ---------------------------------------------------------------- contract validation


def _transcript(**overrides):
    base = dict(
        video_id=EXAMPLE_ID,
        source_url=EXAMPLE_URL,
        metadata=VideoMetadata(video_id=EXAMPLE_ID),
        track=track("en"),
        segments=[
            TranscriptSegment(index=0, start=0, duration=1, text="a"),
            TranscriptSegment(index=1, start=1, duration=1, text="b"),
        ],
    )
    base.update(overrides)
    return Transcript(**base)


def test_contract_rejects_non_english_track():
    with pytest.raises(ValidationError):
        _transcript(track=track("de"))


def test_contract_rejects_empty_segments():
    with pytest.raises(ValidationError):
        _transcript(segments=[])


def test_contract_rejects_non_monotonic_starts():
    with pytest.raises(ValidationError):
        _transcript(
            segments=[
                TranscriptSegment(index=0, start=5, duration=1, text="a"),
                TranscriptSegment(index=1, start=1, duration=1, text="b"),
            ]
        )


def test_contract_rejects_gapped_indices():
    with pytest.raises(ValidationError):
        _transcript(
            segments=[
                TranscriptSegment(index=0, start=0, duration=1, text="a"),
                TranscriptSegment(index=2, start=1, duration=1, text="b"),
            ]
        )


def test_contract_json_roundtrip():
    t = _transcript()
    again = Transcript.model_validate_json(t.model_dump_json())
    assert again.content_sha256 == t.content_sha256
