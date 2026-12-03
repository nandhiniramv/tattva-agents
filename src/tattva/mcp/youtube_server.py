"""MCP server exposing YouTube transcript tools backed by the Tattva transcript gateway.

Run (stdio transport, for Antigravity / Claude Desktop / any MCP client)::

    tattva-youtube-mcp
    # or: python -m tattva.mcp.youtube_server

Design note: the LangGraph pipeline calls ``TranscriptGateway`` directly (the
design deliberately avoids unrestricted agent tool use). These MCP tools are
for interactive exploration, debugging, annotation of the benchmark set, and
for external agents that want the same validated transcripts.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from functools import wraps
from typing import Any, ParamSpec

from mcp.server.mcpserver import MCPServer

from tattva.gateway.errors import GatewayError
from tattva.gateway.gateway import TranscriptGateway
from tattva.gateway.models import Transcript, TranscriptSegment, format_timestamp
from tattva.observability import traceable

P = ParamSpec("P")

mcp = MCPServer(
    "tattva-youtube",
    instructions=(
        "Tools for reading English captions of YouTube videos. Always call "
        "check_english_captions first for a new URL. Cite evidence using the "
        "segment 'url' (timestamp deep link) returned by the tools."
    ),
)

_gateway: TranscriptGateway | None = None


class _ToolResultFailure(RuntimeError):
    def __init__(self, result: dict[str, Any], error_code: str):
        super().__init__(f"MCP tool returned failure: {error_code}")
        self.result = result


def _trace_tool_inputs(_: Any) -> dict[str, Any]:
    return {}


def _trace_tool_outputs(output: Any) -> dict[str, Any]:
    if not isinstance(output, dict):
        return {"success": True}
    summary: dict[str, Any] = {"success": True}
    for key in ("video_id", "supported", "segment_count", "start_index", "next_index"):
        if key in output:
            summary[key] = output[key]
    return summary


def _traced_tool(
    name: str,
) -> Callable[[Callable[P, dict[str, Any]]], Callable[P, dict[str, Any]]]:
    def decorate(function: Callable[P, dict[str, Any]]) -> Callable[P, dict[str, Any]]:
        @traceable(
            name=name,
            run_type="tool",
            process_inputs=_trace_tool_inputs,
            process_outputs=_trace_tool_outputs,
        )
        @wraps(function)
        def traced(*args: P.args, **kwargs: P.kwargs) -> dict[str, Any]:
            result = function(*args, **kwargs)
            if result.get("ok") is False:
                error = result.get("error")
                error_code = (
                    error.get("code")
                    if isinstance(error, dict)
                    else result.get("error_code", "unknown")
                )
                raise _ToolResultFailure(result, str(error_code or "unknown"))
            return result

        @wraps(function)
        def preserve_mcp_result(*args: P.args, **kwargs: P.kwargs) -> dict[str, Any]:
            try:
                return traced(*args, **kwargs)
            except _ToolResultFailure as failure:
                return failure.result

        return preserve_mcp_result

    return decorate


def get_gateway() -> TranscriptGateway:
    global _gateway
    if _gateway is None:
        _gateway = TranscriptGateway.from_env()
    return _gateway


def set_gateway(gateway: TranscriptGateway | None) -> None:
    """Inject a gateway (used by tests)."""
    global _gateway
    _gateway = gateway


def _segment_dict(t: Transcript, s: TranscriptSegment) -> dict[str, Any]:
    return {
        "index": s.index,
        "start": s.start,
        "end": s.end,
        "timestamp": format_timestamp(s.start),
        "url": t.segment_url(s),
        "text": s.text,
    }


def _error(err: GatewayError) -> dict[str, Any]:
    return {"ok": False, "error": err.to_dict()}


def _validation_error(message: str) -> dict[str, Any]:
    return {
        "ok": False,
        "error": {
            "code": "invalid_arguments",
            "message": message,
            "video_id": None,
            "retryable": False,
        },
    }


def _unexpected_error(exc: Exception) -> dict[str, Any]:
    return {
        "ok": False,
        "error": {
            "code": "internal_error",
            "message": f"{type(exc).__name__}: {exc}",
            "video_id": None,
            "retryable": False,
        },
    }


def _header(t: Transcript) -> dict[str, Any]:
    return {
        "ok": True,
        "video_id": t.video_id,
        "url": t.canonical_url,
        "title": t.metadata.title,
        "channel": t.metadata.channel,
        "language_code": t.track.language_code,
        "auto_generated": t.track.is_generated,
        "segment_count": len(t.segments),
        "duration_seconds": t.duration_seconds,
        "content_sha256": t.content_sha256,
    }


@mcp.tool()
@_traced_tool("youtube.check_english_captions")
def check_english_captions(url: str, refresh: bool = False) -> dict[str, Any]:
    """Check whether a YouTube video has accessible English captions.

    Args:
        url: Any YouTube URL (youtu.be, watch?v=, shorts, embed, live) or an 11-char video ID.
        refresh: bypass the local cache and query YouTube directly.

    Returns supported=true with the selected track, or supported=false with an
    error_code (invalid_url, captions_disabled, no_english_captions, ...) and message.
    """
    try:
        return get_gateway().check_captions(url, refresh=refresh).model_dump(mode="json")
    except Exception as exc:  # noqa: BLE001
        return _unexpected_error(exc)


@mcp.tool()
@_traced_tool("youtube.get_video_metadata")
def get_video_metadata(url: str, refresh: bool = False) -> dict[str, Any]:
    """Get title, channel and thumbnail for a YouTube video (uses local cache if available)."""
    try:
        metadata = get_gateway().get_metadata(url, refresh=refresh)
    except GatewayError as err:
        return _error(err)
    except Exception as exc:  # noqa: BLE001
        return _unexpected_error(exc)
    return {"ok": True, **metadata.model_dump(mode="json")}


@mcp.tool()
@_traced_tool("youtube.get_transcript")
def get_transcript(
    url: str,
    output_format: str = "timestamped_text",
    start_index: int = 0,
    max_segments: int = 2000,
    refresh: bool = False,
) -> dict[str, Any]:
    """Fetch the English transcript of a YouTube video.

    Args:
        url: YouTube URL or video ID.
        output_format: "timestamped_text" (compact, one "[mm:ss] text" line per segment)
            or "segments" (structured list with index/start/end/url/text).
        start_index: first segment index to return (for paging long videos).
        max_segments: maximum number of segments to return in this call.
        refresh: re-download instead of using the frozen cached copy.
    """
    if output_format not in {"timestamped_text", "segments"}:
        return _validation_error(
            f"Unsupported output_format {output_format!r}. "
            "Use 'timestamped_text' or 'segments'."
        )
    if start_index < 0:
        return _validation_error("start_index must be >= 0.")
    if max_segments < 1:
        return _validation_error("max_segments must be >= 1.")

    try:
        t = get_gateway().fetch(url, refresh=refresh)
    except GatewayError as err:
        return _error(err)
    except Exception as exc:  # noqa: BLE001
        return _unexpected_error(exc)

    page = t.segments[start_index : start_index + max_segments]
    next_index = start_index + len(page)
    result = {
        **_header(t),
        "start_index": start_index,
        "next_index": next_index if next_index < len(t.segments) else None,
    }
    if output_format == "segments":
        result["segments"] = [_segment_dict(t, s) for s in page]
    else:
        result["text"] = "\n".join(f"[{format_timestamp(s.start)}] {s.text}" for s in page)
    return result


@mcp.tool()
@_traced_tool("youtube.get_transcript_window")
def get_transcript_window(url: str, start_seconds: float, end_seconds: float) -> dict[str, Any]:
    """Return transcript segments overlapping [start_seconds, end_seconds].

    Use this to verify that a note's timestamp citation is supported by what was said.
    """
    if end_seconds < start_seconds:
        start_seconds, end_seconds = end_seconds, start_seconds
    try:
        t = get_gateway().fetch(url)
    except GatewayError as err:
        return _error(err)
    except Exception as exc:  # noqa: BLE001
        return _unexpected_error(exc)
    window = t.window(start_seconds, end_seconds)
    return {
        "ok": True,
        "video_id": t.video_id,
        "start_seconds": start_seconds,
        "end_seconds": end_seconds,
        "in_range": start_seconds <= t.duration_seconds,
        "segments": [_segment_dict(t, s) for s in window],
        "text": " ".join(s.text for s in window),
    }


@mcp.tool()
@_traced_tool("youtube.search_transcript")
def search_transcript(url: str, query: str, limit: int = 10) -> dict[str, Any]:
    """Keyword search over a video's transcript (case-insensitive, all terms must match).

    This is a lexical helper for humans/agents. Semantic retrieval for the
    pipeline lives in the Chroma-backed Evidence retriever.
    """
    if limit < 1:
        return _validation_error("limit must be >= 1.")
    try:
        t = get_gateway().fetch(url)
    except GatewayError as err:
        return _error(err)
    except Exception as exc:  # noqa: BLE001
        return _unexpected_error(exc)
    terms = [w for w in re.findall(r"\w+", query.lower()) if w]
    if not terms:
        return {"ok": True, "video_id": t.video_id, "query": query, "matches": []}

    # Search a sliding window of 3 segments so phrases split across cues still match.
    matches: list[dict[str, Any]] = []
    segs = t.segments
    seen: set[int] = set()
    for i in range(len(segs)):
        if i in seen:
            continue
        window = segs[i : i + 3]
        context = " ".join(s.text for s in window)
        if not all(term in context.lower() for term in terms):
            continue
        hit = next(s for s in window if any(term in s.text.lower() for term in terms))
        seen.update(s.index for s in window)
        matches.append({**_segment_dict(t, hit), "context": context})
        if len(matches) >= max(1, limit):
            break
    return {"ok": True, "video_id": t.video_id, "query": query, "matches": matches}


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
