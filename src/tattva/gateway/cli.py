"""CLI: ``tattva-gateway <url>`` or ``tattva-gateway --from-json <captions.json> [--url <url>]``.

Exit codes: 0 = ok, 2 = unsupported input (out of MVP scope), 3 = upstream/YouTube error.
"""

from __future__ import annotations

import argparse
import functools
import json
import sys
from pathlib import Path

from tattva.gateway.caption_saver import save_captions
from tattva.gateway.errors import GatewayError, UnsupportedInputError
from tattva.gateway.gateway import TranscriptGateway


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tattva-gateway", description=__doc__)
    parser.add_argument(
        "target",
        nargs="?",
        help="YouTube URL, 11-character video ID, or path to a saved caption JSON file",
    )
    parser.add_argument(
        "--from-json",
        type=Path,
        default=None,
        help="Load and validate captions from a saved JSON file without contacting YouTube",
    )
    parser.add_argument(
        "--url",
        default=None,
        help="YouTube URL or video ID (required with --from-json if not embedded in the JSON)",
    )
    parser.add_argument("--check", action="store_true", help="only check English captions")
    parser.add_argument(
        "--capture",
        action="store_true",
        help="on cache miss, capture captions in a visible local Playwright browser",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="run Playwright headless when --capture is set",
    )
    parser.add_argument(
        "--format", choices=["json", "text", "summary"], default="summary", help="output format"
    )
    parser.add_argument("--out", type=Path, help="write output to this file instead of stdout")
    parser.add_argument("--refresh", action="store_true", help="ignore the frozen cache copy")
    args = parser.parse_args(argv)

    if args.from_json is None and args.target is None:
        parser.error("Provide a YouTube URL/video ID or --from-json <captions.json>.")

    gateway = TranscriptGateway.from_env(use_caption_saver=args.capture or None)
    if args.capture and args.headless:
        gateway.caption_saver = functools.partial(save_captions, headless=True)

    if args.check:
        if args.from_json is not None or args.target is None:
            parser.error("--check requires a YouTube URL or video ID.")
        result = gateway.check_captions(args.target, refresh=args.refresh)
        print(result.model_dump_json(indent=2))
        return 0 if result.supported else 2

    try:
        if args.from_json is not None:
            transcript = gateway.load_json(args.from_json, source_url_or_id=args.url)
        else:
            assert args.target is not None
            transcript = gateway.ingest(
                args.target,
                source_url_or_id=args.url,
                refresh=args.refresh,
            )
    except GatewayError as err:
        print(json.dumps({"error": err.to_dict()}, indent=2), file=sys.stderr)
        return 2 if isinstance(err, UnsupportedInputError) else 3

    if args.format == "json":
        output = transcript.model_dump_json(indent=2)
    elif args.format == "text":
        output = transcript.to_timestamped_text()
    else:
        t = transcript
        kind = "auto-generated" if t.track.is_generated else "manual"
        output = "\n".join(
            [
                f"video_id : {t.video_id}",
                f"title    : {t.metadata.title}",
                f"channel  : {t.metadata.channel}",
                f"captions : {t.track.language_code} ({kind})",
                f"segments : {len(t.segments)}",
                f"duration : {t.duration_seconds:.0f}s",
                f"sha256   : {t.content_sha256[:16]}…",
                "",
                *[f"  {s.index:>4}  {t.segment_url(s)}  {s.text}" for s in t.segments[:5]],
                "  ...",
            ]
        )

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(output, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
