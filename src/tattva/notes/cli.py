"""CLI: ``tattva-notes <transcript.json>`` (section-wise, checkpointed Baseline A generator)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pydantic import ValidationError

from tattva.gateway.models import Transcript, format_timestamp
from tattva.indexing.chroma import ChromaPassageStore
from tattva.indexing.models import Passage
from tattva.indexing.passages import PassageIndexer, passages_match
from tattva.llm.client import LiteLLMClient, LLMError
from tattva.notes.checkpoints import DEFAULT_CHECKPOINT_DIR, SectionCheckpointStore
from tattva.notes.generator import NotesGenerator
from tattva.notes.sections import SectionConfig


def _load_chroma_passages(
    transcript: Transcript,
    *,
    chroma_dir: Path,
    collection: str,
) -> list[Passage] | None:
    video_id = transcript.video_id
    if not chroma_dir.is_dir():
        return None
    try:
        with ChromaPassageStore(chroma_dir, collection_name=collection) as store:
            passages = store.get_video_passages(video_id)
            if passages and not passages_match(passages, PassageIndexer().build(transcript)):
                print(
                    f"Warning: stored Chroma passages for {video_id} come from another "
                    "transcript version or chunking; rebuilding with PassageIndexer.",
                    file=sys.stderr,
                )
                return None
            return passages or None
    except (OSError, ValueError) as exc:
        print(
            f"Warning: could not read Chroma passages for {video_id} ({exc}); "
            "falling back to PassageIndexer.",
            file=sys.stderr,
        )
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tattva-notes", description=__doc__)
    parser.add_argument("transcript", type=Path, help="cached gateway transcript JSON file")
    parser.add_argument("--model", default=None, help="LiteLLM model name (overrides .env)")
    parser.add_argument("--chroma-dir", type=Path, default=Path("data/chroma"))
    parser.add_argument("--collection", default="tattva_passages")
    parser.add_argument(
        "--checkpoint-dir",
        type=Path,
        default=Path(DEFAULT_CHECKPOINT_DIR),
        help="directory for reusable per-section checkpoints",
    )
    parser.add_argument(
        "--refresh", action="store_true", help="ignore existing section checkpoints"
    )
    parser.add_argument("--section-minutes", type=float, default=5.0)
    parser.add_argument("--section-output-tokens", type=int, default=600)
    parser.add_argument("--max-input-tokens", type=int, default=None)
    parser.add_argument(
        "--detail",
        choices=["concise", "standard", "detailed"],
        default="standard",
        help="duration-scaled note length preset",
    )
    parser.add_argument("--max-ideas", type=int, default=None)
    parser.add_argument("--max-claims", type=int, default=None)
    parser.add_argument("--format", choices=["summary", "json"], default="summary")
    parser.add_argument("--out", type=Path, default=None, help="write output to file")
    args = parser.parse_args(argv)

    try:
        transcript = Transcript.model_validate_json(args.transcript.read_text(encoding="utf-8"))
        section_config = SectionConfig(
            target_duration_seconds=args.section_minutes * 60.0,
            section_output_tokens=args.section_output_tokens,
            max_input_tokens=args.max_input_tokens,
        )
    except (OSError, ValidationError, ValueError) as exc:
        print(f"Unable to load transcript JSON or settings: {exc}", file=sys.stderr)
        return 2

    passages = _load_chroma_passages(
        transcript,
        chroma_dir=args.chroma_dir,
        collection=args.collection,
    )

    client = LiteLLMClient(model=args.model) if args.model else LiteLLMClient.from_env()
    generator = NotesGenerator(
        client,
        section_config=section_config,
        checkpoint_store=SectionCheckpointStore(args.checkpoint_dir),
    )

    try:
        note = generator.generate(
            transcript,
            passages,
            detail=args.detail,
            max_ideas=args.max_ideas,
            max_claims=args.max_claims,
            refresh_checkpoints=args.refresh,
        )
    except (LLMError, ValueError) as exc:
        print(f"Note generation failed: {exc}", file=sys.stderr)
        return 3

    if args.format == "json":
        output = note.model_dump_json(indent=2)
    else:
        lines = [
            f"# {note.title or note.video_id}",
            (
                f"Channel: {note.channel or 'Unknown'} | "
                f"Model: {note.model_name} | Mode: {note.pipeline_mode}"
            ),
            "",
            "## Summary",
            note.summary,
            "",
            "## Key Ideas",
        ]
        for idea in note.key_ideas:
            c = idea.citations[0]
            lines.append(
                f"- **{idea.title}**: {idea.summary} "
                f"([{format_timestamp(c.start_seconds)}]({c.timestamp_url}))"
            )
        lines.append("")
        lines.append("## Attributed Claims")
        for claim in note.claims:
            c = claim.citations[0]
            hedge = " *(hedged)*" if claim.speaker_hedging else ""
            lines.append(
                f"- {claim.statement}{hedge} "
                f"([{format_timestamp(c.start_seconds)}]({c.timestamp_url}))"
            )
        output = "\n".join(lines)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(output, encoding="utf-8")
        stats = generator.last_run_stats
        if stats is not None:
            print(
                f"wrote {args.out} "
                f"(passages={stats.passage_count}, sections={stats.section_count}, "
                f"reused={stats.reused_sections}, splits={stats.split_count}, "
                f"merge_rounds={stats.merge_rounds}, elapsed={stats.elapsed_seconds}s)"
            )
        else:
            print(f"wrote {args.out}")
    else:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
