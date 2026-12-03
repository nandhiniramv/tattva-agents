import pytest

from conftest import EXAMPLE_ID, EXAMPLE_URL
from tattva.mcp import youtube_server as srv


@pytest.fixture(autouse=True)
def _inject(gateway):
    srv.set_gateway(gateway)
    yield
    srv.set_gateway(None)


def test_check_tool():
    r = srv.check_english_captions(EXAMPLE_URL)
    assert r["supported"] is True
    assert r["selected_track"]["language_code"] == "en"


def test_check_tool_unsupported():
    r = srv.check_english_captions("germanOnly1")
    assert r["supported"] is False
    assert r["error_code"] == "no_english_captions"


def test_get_transcript_text():
    r = srv.get_transcript(EXAMPLE_URL)
    assert r["ok"] and r["video_id"] == EXAMPLE_ID
    assert r["text"].splitlines()[0] == "[00:00] Welcome to the talk & thanks"
    assert r["next_index"] is None


def test_get_transcript_paging_segments():
    r = srv.get_transcript(EXAMPLE_URL, output_format="segments", start_index=1, max_segments=2)
    assert [s["index"] for s in r["segments"]] == [1, 2]
    assert r["next_index"] == 3
    assert r["segments"][0]["url"].endswith("&t=2s")


def test_get_transcript_error_is_structured():
    r = srv.get_transcript("https://vimeo.com/1")
    assert r == {
        "ok": False,
        "error": {
            "code": "invalid_url",
            "message": r["error"]["message"],
            "video_id": None,
            "retryable": False,
        },
    }


def test_window_tool():
    r = srv.get_transcript_window(EXAMPLE_URL, 60, 62)
    assert [s["text"] for s in r["segments"]] == ["thanks for watching"]


def test_search_tool():
    r = srv.search_transcript(EXAMPLE_URL, "grounded generation")
    assert len(r["matches"]) == 1
    assert r["matches"][0]["timestamp"] == "00:07"


def test_search_across_cue_boundary():
    r = srv.search_transcript(EXAMPLE_URL, "retrieval grounded")
    assert r["matches"], "phrase split across cues should still match"


def test_metadata_tool_invalid():
    assert srv.get_video_metadata("nope")["ok"] is False


def test_tool_argument_validation():
    bad_fmt = srv.get_transcript(EXAMPLE_URL, output_format="xml")
    assert bad_fmt["ok"] is False and bad_fmt["error"]["code"] == "invalid_arguments"

    bad_max = srv.get_transcript(EXAMPLE_URL, max_segments=0)
    assert bad_max["ok"] is False and bad_max["error"]["code"] == "invalid_arguments"

    bad_limit = srv.search_transcript(EXAMPLE_URL, "agents", limit=0)
    assert bad_limit["ok"] is False and bad_limit["error"]["code"] == "invalid_arguments"


async def _list_tools():
    return await srv.mcp.list_tools()


def test_tools_registered():
    import asyncio

    names = {t.name for t in asyncio.run(_list_tools())}
    assert names == {
        "check_english_captions",
        "get_video_metadata",
        "get_transcript",
        "get_transcript_window",
        "search_transcript",
    }
