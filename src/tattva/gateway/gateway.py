"""Component 1 — Transcript gateway.

Responsibilities (and nothing more):

1. Resolve the user's URL to a video ID.
2. Check that an accessible **English** caption track exists; otherwise return a
   clear unsupported-input error (MVP scope rule).
3. Fetch that track, apply *lossless-intent* cleanup (HTML entities, line breaks,
   empty cues) and emit a validated, frozen ``Transcript`` contract.

Chunking, passage IDs and embeddings belong to the Passage indexer (component 2).
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from tattva.gateway.backends import CaptionBackend
from tattva.gateway.cache import DEFAULT_CACHE_DIR, TranscriptCache
from tattva.gateway.caption_saver import save_captions
from tattva.gateway.errors import ErrorCode, GatewayError, UnsupportedInputError
from tattva.gateway.metadata import MetadataClient, OEmbedMetadataClient
from tattva.gateway.models import (
    CaptionAvailability,
    CaptionTrack,
    Transcript,
    VideoMetadata,
)
from tattva.gateway.parser import build_segments, clean_text, parse_transcript
from tattva.gateway.url import extract_video_id

DEFAULT_PREFERRED_CODES: tuple[str, ...] = ("en", "en-US", "en-GB")
_DEFAULT_CACHE: object = object()

CaptionSaverFn = Callable[..., Transcript | Mapping[str, Any]]
TranscriptParserFn = Callable[..., Transcript]

__all__ = [
    "DEFAULT_PREFERRED_CODES",
    "TranscriptGateway",
    "build_segments",
    "clean_text",
    "select_english_track",
]


def select_english_track(
    tracks: Iterable[CaptionTrack],
    *,
    allow_generated: bool = True,
    preferred_codes: Sequence[str] = DEFAULT_PREFERRED_CODES,
) -> CaptionTrack | None:
    """Pick the best English track.

    Order: manually-created before auto-generated, then by ``preferred_codes``
    order, then any other regional English variant (alphabetical).
    Translated tracks are never used (non-English sources are out of scope).
    """
    rank = {code.lower(): i for i, code in enumerate(preferred_codes)}
    candidates = [
        t for t in tracks if t.is_english and (allow_generated or not t.is_generated)
    ]
    if not candidates:
        return None
    return min(
        candidates,
        key=lambda t: (
            t.is_generated,
            rank.get(t.language_code.lower(), len(rank)),
            t.language_code.lower(),
        ),
    )


class TranscriptGateway:
    def __init__(
        self,
        backend: CaptionBackend | None = None,
        *,
        metadata_client: MetadataClient | None = None,
        cache: TranscriptCache | None | object = _DEFAULT_CACHE,
        allow_generated: bool = True,
        preferred_codes: Sequence[str] = DEFAULT_PREFERRED_CODES,
        caption_saver: CaptionSaverFn | None = None,
        parser: TranscriptParserFn | None = None,
    ):
        if backend is None and caption_saver is None:
            from tattva.gateway.backends import YouTubeTranscriptApiBackend

            backend = YouTubeTranscriptApiBackend()
        if cache is _DEFAULT_CACHE:
            cache_dir = os.getenv("TATTVA_CACHE_DIR", DEFAULT_CACHE_DIR)
            resolved_cache: TranscriptCache | None = (
                TranscriptCache(cache_dir) if cache_dir else None
            )
        else:
            resolved_cache = cache  # type: ignore[assignment]
        self.backend = backend
        self.metadata_client = metadata_client or OEmbedMetadataClient()
        self.cache = resolved_cache
        self.allow_generated = allow_generated
        self.preferred_codes = tuple(preferred_codes)
        self.caption_saver = caption_saver
        self.parser: TranscriptParserFn = parser or parse_transcript

    @classmethod
    def from_env(cls, *, use_caption_saver: bool | None = None) -> TranscriptGateway:
        allow_generated = os.getenv("TATTVA_ALLOW_GENERATED", "true").lower() not in {
            "0",
            "false",
            "no",
        }
        cache_dir = os.getenv("TATTVA_CACHE_DIR", DEFAULT_CACHE_DIR)
        if use_caption_saver is None:
            use_caption_saver = os.getenv("TATTVA_CAPTURE_MODE", "").lower() == "playwright"
        return cls(
            cache=TranscriptCache(cache_dir) if cache_dir else None,
            allow_generated=allow_generated,
            caption_saver=save_captions if use_caption_saver else None,
        )

    # ------------------------------------------------------------------ check
    def check_captions(self, url_or_id: str, *, refresh: bool = False) -> CaptionAvailability:
        """Pre-flight: never raises; returns ``supported=False`` with a reason instead."""
        try:
            video_id = extract_video_id(url_or_id)
        except GatewayError as err:
            return CaptionAvailability(
                video_id="", supported=False, error_code=err.code.value, message=err.message
            )

        if self.cache and not refresh:
            cached = self.cache.get(video_id)
            if cached is not None and (self.allow_generated or not cached.track.is_generated):
                kind = "auto-generated" if cached.track.is_generated else "manually-created"
                return CaptionAvailability(
                    video_id=video_id,
                    supported=True,
                    selected_track=cached.track,
                    available_tracks=[cached.track],
                    message=f"Using cached {kind} English captions ({cached.track.language_code}).",
                )

        if self.backend is None:
            from tattva.gateway.backends import YouTubeTranscriptApiBackend

            self.backend = YouTubeTranscriptApiBackend()

        try:
            tracks = self.backend.list_tracks(video_id)
        except GatewayError as err:
            return CaptionAvailability(
                video_id=video_id,
                supported=False,
                error_code=err.code.value,
                message=err.message,
            )

        track = select_english_track(
            tracks, allow_generated=self.allow_generated, preferred_codes=self.preferred_codes
        )
        if track is None:
            err = self._no_english_error(video_id, tracks)
            return CaptionAvailability(
                video_id=video_id,
                supported=False,
                available_tracks=tracks,
                error_code=err.code.value,
                message=err.message,
            )
        kind = "auto-generated" if track.is_generated else "manually-created"
        return CaptionAvailability(
            video_id=video_id,
            supported=True,
            selected_track=track,
            available_tracks=tracks,
            message=f"Using {kind} English captions ({track.language_code}).",
        )

    # --------------------------------------------------------------- metadata
    def get_metadata(self, url_or_id: str, *, refresh: bool = False) -> VideoMetadata:
        """Return video metadata, using the local cache if the video was already fetched."""
        video_id = extract_video_id(url_or_id)
        if self.cache and not refresh:
            cached = self.cache.get(video_id)
            if cached is not None:
                return cached.metadata
        return self.metadata_client.get(video_id)

    # ------------------------------------------------------------------ fetch
    def fetch(self, url_or_id: str, *, refresh: bool = False) -> Transcript:
        """Return a validated English ``Transcript`` or raise ``GatewayError``."""
        video_id = extract_video_id(url_or_id)

        if self.cache and not refresh:
            cached = self.cache.get(video_id)
            if cached is not None and (self.allow_generated or not cached.track.is_generated):
                return self.parser(cached)

        if self.caption_saver is not None:
            saved = self.caption_saver(
                url_or_id,
                cache=self.cache,
                allow_generated=self.allow_generated,
                refresh=refresh,
                parser=self.parser,
            )
            transcript = self.parser(saved, source_url_or_id=url_or_id)
            if self.cache and not self.cache.has(transcript.video_id):
                self.cache.put(transcript)
            return transcript

        assert self.backend is not None
        tracks = self.backend.list_tracks(video_id)
        track = select_english_track(
            tracks, allow_generated=self.allow_generated, preferred_codes=self.preferred_codes
        )
        if track is None:
            raise self._no_english_error(video_id, tracks)

        segments = build_segments(self.backend.fetch_track(video_id, track))
        if not segments:
            raise UnsupportedInputError(
                ErrorCode.EMPTY_TRANSCRIPT,
                "The English caption track is empty.",
                video_id=video_id,
            )

        transcript = self.parser(
            Transcript(
                video_id=video_id,
                source_url=url_or_id.strip(),
                metadata=self.metadata_client.get(video_id),
                track=track,
                segments=segments,
            )
        )
        if self.cache:
            self.cache.put(transcript)
        return transcript

    # ------------------------------------------------------------- saved JSON
    def load_json(
        self,
        payload: Path | str | bytes | Mapping[str, Any] | list[Mapping[str, Any]],
        *,
        source_url_or_id: str | None = None,
        save_to_cache: bool = True,
    ) -> Transcript:
        """Validate saved caption JSON through the shared parser without contacting YouTube."""
        transcript = self.parser(payload, source_url_or_id=source_url_or_id)
        if not self.allow_generated and transcript.track.is_generated:
            raise UnsupportedInputError(
                ErrorCode.NO_ENGLISH_CAPTIONS,
                "Supplied captions are auto-generated and TATTVA_ALLOW_GENERATED=false.",
                video_id=transcript.video_id,
            )
        if save_to_cache and self.cache is not None:
            self.cache.put(transcript)
        return transcript

    def ingest(
        self,
        source: str | Path,
        *,
        source_url_or_id: str | None = None,
        refresh: bool = False,
        save_to_cache: bool = True,
    ) -> Transcript:
        """Accept either a YouTube URL/ID or a saved caption JSON file path."""
        if isinstance(source, Path) or (isinstance(source, str) and Path(source).is_file()):
            return self.load_json(
                Path(source),
                source_url_or_id=source_url_or_id,
                save_to_cache=save_to_cache,
            )
        return self.fetch(str(source), refresh=refresh)

    # --------------------------------------------------------------- helpers
    def _no_english_error(
        self, video_id: str, tracks: Sequence[CaptionTrack]
    ) -> UnsupportedInputError:
        if not tracks:
            return UnsupportedInputError(
                ErrorCode.CAPTIONS_DISABLED,
                "This video has no captions. Tattva only supports videos with English captions.",
                video_id=video_id,
            )
        if not self.allow_generated and any(t.is_english for t in tracks):
            return UnsupportedInputError(
                ErrorCode.NO_ENGLISH_CAPTIONS,
                "Only auto-generated English captions are available and they are disabled "
                "by configuration (TATTVA_ALLOW_GENERATED=false).",
                video_id=video_id,
            )
        langs = ", ".join(sorted({t.language_code for t in tracks}))
        return UnsupportedInputError(
            ErrorCode.NO_ENGLISH_CAPTIONS,
            f"No English captions available (found: {langs}). "
            "Non-English and translated captions are out of scope for Tattva.",
            video_id=video_id,
        )
