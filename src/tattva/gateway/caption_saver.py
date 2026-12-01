"""Local caption saver submodule (Playwright visible browser + cache-first persistence).

Checks the existing ``TranscriptCache`` first before launching a browser or
contacting YouTube. On a cache miss, opens the video in a visible local
Playwright Chromium window, clicks "Show transcript", prefers manually uploaded
English captions when identifiable, validates the captured JSON against the
shared ``parse_transcript`` contract, and saves it via ``TranscriptCache.put``.

If capture is blocked (CAPTCHA/anti-bot check, missing Playwright, unavailable
transcript, or validation failure), reports the reason along with instructions
to continue using a saved caption JSON file, and leaves existing cache entries
untouched.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from tattva.gateway.cache import DEFAULT_CACHE_DIR, TranscriptCache
from tattva.gateway.errors import (
    SAVED_JSON_HINT,
    ErrorCode,
    GatewayError,
    UnsupportedInputError,
    UpstreamError,
)
from tattva.gateway.models import CaptionTrack, Transcript
from tattva.gateway.parser import parse_transcript
from tattva.gateway.url import canonical_url, extract_video_id

BrowserCaptureFn = Callable[..., dict[str, Any]]
TranscriptParserFn = Callable[..., Transcript]

_AUTO_GENERATED_RE = re.compile(r"auto[\s-]*generated", re.IGNORECASE)
_ENGLISH_LABEL_RE = re.compile(r"\benglish\b", re.IGNORECASE)
_BLOCKED_MARKERS = (
    "confirm you're not a bot",
    "confirm you\u2019re not a bot",
    "unusual traffic",
    "before you continue to youtube",
    "verify it's you",
    "recaptcha",
)


def select_english_label(
    labels: Sequence[str], *, allow_generated: bool = True
) -> tuple[str, bool] | None:
    """Pick the best English track label from YouTube's transcript language menu.

    Returns ``(label, is_generated)`` preferring manually uploaded English
    captions over auto-generated English captions, or ``None`` if no eligible
    English label is found.
    """
    candidates: list[tuple[bool, int, str]] = []
    for idx, raw in enumerate(labels):
        label = raw.strip()
        if not label or not _ENGLISH_LABEL_RE.search(label):
            continue
        is_generated = bool(_AUTO_GENERATED_RE.search(label))
        if is_generated and not allow_generated:
            continue
        candidates.append((is_generated, idx, label))
    if not candidates:
        return None
    # False (manual) sorts before True (auto-generated); preserve menu order for ties.
    is_generated, _, chosen = min(candidates, key=lambda item: (item[0], item[1]))
    return chosen, is_generated


def _page_block_reason(body_text: str) -> str | None:
    lowered = body_text.lower()
    for marker in _BLOCKED_MARKERS:
        if marker in lowered:
            return f"YouTube presented an interactive gate ({marker!r})."
    return None


def _looks_like_latin_script(segments: Sequence[dict[str, Any]], *, min_ratio: float = 0.7) -> bool:
    """True if at least ``min_ratio`` of alphabetic characters are ASCII/Latin letters.

    Guards against YouTube's newer transcript panel rendering a non-English default
    track (e.g. Hindi/Devanagari) on multilingual videos that lack a panel switcher.
    """
    sample = " ".join(str(s.get("text", "")) for s in segments[:40])
    alpha = [ch for ch in sample if ch.isalpha()]
    if not alpha:
        return True
    latin = sum(1 for ch in alpha if ("A" <= ch <= "Z") or ("a" <= ch <= "z"))
    return (latin / len(alpha)) >= min_ratio


def capture_youtube_captions_playwright(
    video_id: str,
    *,
    allow_generated: bool = True,
    headless: bool = False,
    timeout_ms: int = 30_000,
) -> dict[str, Any]:
    """Open ``video_id`` in a visible local Chromium browser and extract English captions.

    Returns a raw JSON-serializable dict matching the ``parse_transcript`` contract.
    Never attempts to solve or bypass CAPTCHAs / anti-bot gates.
    """
    try:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise UpstreamError(
            ErrorCode.CAPTURE_BLOCKED,
            "Playwright is not installed. Install it with "
            '`pip install -e ".[browser]" && playwright install chromium`. '
            f"{SAVED_JSON_HINT}",
            video_id=video_id,
        ) from exc

    url = canonical_url(video_id)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=headless)
            try:
                context = browser.new_context(locale="en-US")
                page = context.new_page()
                page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                page.wait_for_timeout(2000)

                body_text = page.locator("body").inner_text(timeout=5000)
                block_reason = _page_block_reason(body_text)
                if block_reason:
                    raise UpstreamError(
                        ErrorCode.CAPTURE_BLOCKED,
                        f"Automated browser capture was blocked: {block_reason} {SAVED_JSON_HINT}",
                        video_id=video_id,
                    )

                if "video unavailable" in body_text.lower():
                    raise UnsupportedInputError(
                        ErrorCode.VIDEO_UNAVAILABLE,
                        f"This video is unavailable on YouTube. {SAVED_JSON_HINT}",
                        video_id=video_id,
                    )

                # Verify English caption availability from the watch page's player metadata
                # before opening the transcript panel (prevents saving non-English captions).
                from tattva.gateway.gateway import select_english_track

                player_tracks_raw: list[dict[str, Any]] = page.evaluate(
                    """() => {
                        const list =
                            window.ytInitialPlayerResponse?.captions
                                ?.playerCaptionsTracklistRenderer?.captionTracks || [];
                        return list.map(t => ({
                            language_code: t.languageCode || '',
                            language:
                                t.name?.simpleText ||
                                (t.name?.runs || []).map(r => r.text).join('') ||
                                t.languageCode ||
                                '',
                            is_generated: t.kind === 'asr',
                            is_translatable: Boolean(t.isTranslatable),
                        })).filter(t => t.language_code);
                    }"""
                )
                selected_track: CaptionTrack | None = None
                if player_tracks_raw:
                    player_tracks = [CaptionTrack.model_validate(t) for t in player_tracks_raw]
                    selected_track = select_english_track(
                        player_tracks, allow_generated=allow_generated
                    )
                    if selected_track is None:
                        if not allow_generated and any(t.is_english for t in player_tracks):
                            raise UnsupportedInputError(
                                ErrorCode.NO_ENGLISH_CAPTIONS,
                                "Only auto-generated English captions are available and they are "
                                "disabled by configuration (TATTVA_ALLOW_GENERATED=false). "
                                f"{SAVED_JSON_HINT}",
                                video_id=video_id,
                            )
                        langs = ", ".join(sorted({t.language_code for t in player_tracks}))
                        raise UnsupportedInputError(
                            ErrorCode.NO_ENGLISH_CAPTIONS,
                            f"No English captions available (found: {langs}). "
                            "Non-English and translated captions are out of scope for Tattva.",
                            video_id=video_id,
                        )

                # Expand the description so the "Show transcript" button is visible.
                expand = page.locator("tp-yt-paper-button#expand").first
                if expand.count() > 0 and expand.is_visible():
                    expand.click(timeout=5000)
                    page.wait_for_timeout(500)

                show_btn = page.locator(
                    "ytd-video-description-transcript-section-renderer button, "
                    'button:has-text("Show transcript")'
                ).first
                if show_btn.count() == 0:
                    raise UnsupportedInputError(
                        ErrorCode.CAPTIONS_DISABLED,
                        "Could not find a 'Show transcript' button on this video page "
                        "(captions may be disabled or unavailable). "
                        f"{SAVED_JSON_HINT}",
                        video_id=video_id,
                    )
                show_btn.scroll_into_view_if_needed(timeout=timeout_ms)
                show_btn.click(timeout=timeout_ms)

                # Support both YouTube's newer ViewModel DOM and classic Polymer DOM.
                segments_locator = page.locator(
                    "transcript-segment-view-model, ytd-transcript-segment-renderer"
                )
                try:
                    segments_locator.first.wait_for(state="visible", timeout=timeout_ms)
                except PlaywrightTimeoutError as exc:
                    raise UnsupportedInputError(
                        ErrorCode.CAPTIONS_DISABLED,
                        "Timed out waiting for transcript segments to appear after clicking "
                        f"'Show transcript'. {SAVED_JSON_HINT}",
                        video_id=video_id,
                    ) from exc

                # Inspect track language menu (if shown) to prefer manual English captions.
                track_code = selected_track.language_code if selected_track else "en"
                track_label = selected_track.language if selected_track else "English"
                is_generated = selected_track.is_generated if selected_track else False
                is_translatable = selected_track.is_translatable if selected_track else False
                lang_menu = page.locator(
                    "ytd-transcript-footer-renderer tp-yt-paper-dropdown-menu, "
                    "ytd-transcript-search-panel-renderer tp-yt-paper-dropdown-menu"
                ).first
                if lang_menu.count() > 0 and lang_menu.is_visible():
                    current_label = lang_menu.inner_text(timeout=3000).strip()
                    lang_menu.click(timeout=5000)
                    page.wait_for_timeout(400)
                    option_nodes = page.locator(
                        "ytd-transcript-footer-renderer tp-yt-paper-item, "
                        "ytd-transcript-search-panel-renderer tp-yt-paper-item"
                    )
                    labels = [
                        option_nodes.nth(i).inner_text(timeout=2000).strip()
                        for i in range(option_nodes.count())
                    ]
                    if labels:
                        selection = select_english_label(labels, allow_generated=allow_generated)
                        if selection is None:
                            raise UnsupportedInputError(
                                ErrorCode.NO_ENGLISH_CAPTIONS,
                                f"No eligible English caption track in transcript menu "
                                f"(found: {', '.join(labels)}). {SAVED_JSON_HINT}",
                                video_id=video_id,
                            )
                        track_label, is_generated = selection
                        if track_label != current_label:
                            for i, lbl in enumerate(labels):
                                if lbl == track_label:
                                    option_nodes.nth(i).click(timeout=5000)
                                    page.wait_for_timeout(1000)
                                    break
                        else:
                            page.keyboard.press("Escape")
                    elif current_label:
                        track_label = current_label
                        is_generated = bool(_AUTO_GENERATED_RE.search(current_label))

                # Scroll the transcript panel to the bottom so lazy-loaded tail cues
                # on long (>1 hr) videos are rendered before extraction.
                stable_rounds = 0
                prev_count = segments_locator.count()
                for _ in range(25):
                    scrolled = page.evaluate(
                        """() => {
                            const panel = document.querySelector(
                                'ytd-engagement-panel-section-list-renderer'
                                + '[visibility="ENGAGEMENT_PANEL_VISIBILITY_EXPANDED"]'
                            );
                            const targets = [
                                panel && panel.querySelector('#segments-container'),
                                panel && panel.querySelector('#content'),
                                panel && panel.querySelector(
                                    'ytd-transcript-segment-list-renderer'
                                ),
                                document.querySelector('#segments-container'),
                            ].filter(Boolean);
                            let moved = false;
                            for (const el of targets) {
                                const before = el.scrollTop;
                                el.scrollTop = el.scrollHeight;
                                if (el.scrollTop !== before) moved = true;
                            }
                            return moved;
                        }"""
                    )
                    page.wait_for_timeout(350)
                    curr_count = segments_locator.count()
                    if curr_count > prev_count:
                        prev_count = curr_count
                        stable_rounds = 0
                    else:
                        stable_rounds += 1
                        if not scrolled or stable_rounds >= 2:
                            break

                # Extract visible timestamps and caption text in DOM order.
                raw_segments: list[dict[str, Any]] = page.evaluate(
                    """() => {
                        const modern = Array.from(
                            document.querySelectorAll('transcript-segment-view-model')
                        );
                        if (modern.length > 0) {
                            return modern.map(el => {
                                const ts = el.querySelector(
                                    '.ytwTranscriptSegmentViewModelTimestamp'
                                );
                                const txt = el.querySelector(
                                    'span[role="text"], .ytAttributedStringHost'
                                );
                                return {
                                    start: ts ? ts.textContent.trim() : '',
                                    text: txt ? txt.textContent.trim() : '',
                                };
                            }).filter(s => s.start && s.text);
                        }
                        const classic = Array.from(
                            document.querySelectorAll('ytd-transcript-segment-renderer')
                        );
                        return classic.map(el => {
                            const ts = el.querySelector('.segment-timestamp');
                            const txt = el.querySelector('.segment-text');
                            return {
                                start: ts ? ts.textContent.trim() : '',
                                text: txt ? txt.textContent.trim() : '',
                            };
                        }).filter(s => s.start && s.text);
                    }"""
                )

                title_node = page.locator("h1.ytd-watch-metadata yt-formatted-string").first
                title = (
                    title_node.inner_text(timeout=2000).strip()
                    if title_node.count() > 0
                    else page.title().removesuffix(" - YouTube").strip() or None
                )
                channel_node = page.locator("#owner ytd-channel-name a").first
                channel = (
                    channel_node.inner_text(timeout=2000).strip()
                    if channel_node.count() > 0
                    else None
                )
            finally:
                browser.close()
    except GatewayError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise UpstreamError(
            ErrorCode.CAPTURE_BLOCKED,
            f"Local browser caption capture failed: {exc}. {SAVED_JSON_HINT}",
            video_id=video_id,
        ) from exc

    if raw_segments and not _looks_like_latin_script(raw_segments):
        if selected_track is not None:
            from tattva.gateway.backends import YouTubeTranscriptApiBackend

            try:
                api_segments = YouTubeTranscriptApiBackend().fetch_track(video_id, selected_track)
                raw_segments = [
                    {
                        "start": s["start"],
                        "duration": s["duration"],
                        "text": s["text"],
                    }
                    for s in api_segments
                ]
            except GatewayError as exc:
                raise UpstreamError(
                    ErrorCode.CAPTURE_BLOCKED,
                    "YouTube's transcript panel displayed a non-English default track without a "
                    "language switcher, and fetching the English track "
                    f"({selected_track.language_code}) failed: {exc.message} {SAVED_JSON_HINT}",
                    video_id=video_id,
                ) from exc
        else:
            raise UnsupportedInputError(
                ErrorCode.NO_ENGLISH_CAPTIONS,
                "Extracted transcript text does not appear to be English. "
                "Non-English captions are out of scope for Tattva.",
                video_id=video_id,
            )

    return {
        "video_id": video_id,
        "source_url": url,
        "metadata": {
            "video_id": video_id,
            "title": title,
            "channel": channel,
        },
        "track": {
            "language_code": track_code,
            "language": track_label,
            "is_generated": is_generated,
            "is_translatable": is_translatable,
        },
        "segments": raw_segments,
    }


def save_captions(
    url_or_id: str,
    *,
    cache: TranscriptCache | None = None,
    allow_generated: bool = True,
    refresh: bool = False,
    headless: bool = False,
    timeout_ms: int = 30_000,
    browser_capture: BrowserCaptureFn | None = None,
    parser: TranscriptParserFn | None = None,
) -> Transcript:
    """Cache-first local caption saver.

    1. Resolves ``url_or_id`` to ``video_id`` and checks ``cache`` first.
    2. On a cache hit, validates/returns via ``parser`` without launching Playwright.
    3. On a cache miss, captures captions via Playwright (or ``browser_capture``),
       validates against ``parser``, writes via ``cache.put`` (leaving existing
       cache entries untouched on any failure), and returns the parsed ``Transcript``.
    """
    video_id = extract_video_id(url_or_id)
    parse = parser or parse_transcript
    if cache is None:
        cache = TranscriptCache(os.getenv("TATTVA_CACHE_DIR", DEFAULT_CACHE_DIR))

    if not refresh:
        cached = cache.get(video_id)
        if cached is not None and (allow_generated or not cached.track.is_generated):
            return parse(cached)

    capture = browser_capture or capture_youtube_captions_playwright
    raw_payload = capture(
        video_id,
        allow_generated=allow_generated,
        headless=headless,
        timeout_ms=timeout_ms,
    )

    transcript = parse(raw_payload, source_url_or_id=url_or_id)
    if not allow_generated and transcript.track.is_generated:
        raise UnsupportedInputError(
            ErrorCode.NO_ENGLISH_CAPTIONS,
            "Captured captions are auto-generated and TATTVA_ALLOW_GENERATED=false. "
            f"{SAVED_JSON_HINT}",
            video_id=video_id,
        )

    cache.put(transcript)
    return transcript


def main(argv: list[str] | None = None) -> int:
    """Standalone CLI: ``tattva-capture-captions <url>`` (routed through cache-first path)."""
    parser = argparse.ArgumentParser(
        prog="tattva-capture-captions",
        description="Capture English YouTube captions in a visible local browser and cache them.",
    )
    parser.add_argument("url", help="YouTube URL or 11-character video ID")
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=None,
        help="Transcript cache directory (defaults to TATTVA_CACHE_DIR or data/cache/transcripts)",
    )
    parser.add_argument("--refresh", action="store_true", help="ignore existing cached copy")
    parser.add_argument(
        "--headless",
        action="store_true",
        help="run Playwright headless instead of a visible local browser",
    )
    parser.add_argument("--timeout-ms", type=int, default=30_000, help="browser timeout in ms")
    args = parser.parse_args(argv)

    allow_generated = os.getenv("TATTVA_ALLOW_GENERATED", "true").lower() not in {
        "0",
        "false",
        "no",
    }
    cache = TranscriptCache(args.cache_dir) if args.cache_dir else None

    try:
        transcript = save_captions(
            args.url,
            cache=cache,
            allow_generated=allow_generated,
            refresh=args.refresh,
            headless=args.headless,
            timeout_ms=args.timeout_ms,
        )
    except GatewayError as err:
        print(json.dumps({"error": err.to_dict()}, indent=2), file=sys.stderr)
        return 2 if isinstance(err, UnsupportedInputError) else 3

    target_cache = cache or TranscriptCache(os.getenv("TATTVA_CACHE_DIR", DEFAULT_CACHE_DIR))
    print(
        f"Saved {len(transcript.segments)} segments for {transcript.video_id} "
        f"to {target_cache.path_for(transcript.video_id)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
