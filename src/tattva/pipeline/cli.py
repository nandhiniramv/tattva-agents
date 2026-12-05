"""CLI: ``tattva-run <transcript.json>`` (Baseline A, Pipeline B, or A/B comparison)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pydantic import ValidationError

from tattva.evaluation.evaluator import NotesEvaluator
from tattva.evaluation.retriever import EvidenceRetriever
from tattva.gateway.models import Transcript
from tattva.indexing.chroma import ChromaPassageStore
from tattva.indexing.passages import PassageIndexer
from tattva.llm.client import LiteLLMClient, LLMError
from tattva.notes.checkpoints import DEFAULT_CHECKPOINT_DIR, SectionCheckpointStore
from tattva.notes.generator import NotesGenerator
from tattva.notes.prompts import NoteDetailLevel, resolve_note_budget
from tattva.pipeline.graph import (
    DEFAULT_LANGGRAPH_DB,
    TattvaPipeline,
    create_sqlite_checkpointer,
)
from tattva.pipeline.limits import DEFAULT_MAX_MINUTES, RunLimitError, check_length, estimate_ab_run
from tattva.pipeline.reviser import NoteReviser
from tattva.pipeline.runner import run_video_ab, write_arm, write_run_metadata
from tattva.publishing.gdrive import DrivePublishError, GoogleDrivePublisher
from tattva.publishing.markdown import MarkdownPublisher


def _prompt_detail_level(duration_seconds: float) -> NoteDetailLevel:
    """Ask the user for note detail in interactive terminals, defaulting to standard."""
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return "standard"
    minutes = duration_seconds / 60.0
    c_ideas, c_claims = resolve_note_budget(duration_seconds, "concise")
    s_ideas, s_claims = resolve_note_budget(duration_seconds, "standard")
    d_ideas, d_claims = resolve_note_budget(duration_seconds, "detailed")
    print(
        f"Video duration: {minutes:.1f} min — choose note detail level (default: standard):\n"
        f"  1. concise  (~{c_ideas} key ideas, ~{c_claims} claims)\n"
        f"  2. standard (~{s_ideas} key ideas, ~{s_claims} claims) [default]\n"
        f"  3. detailed (~{d_ideas} key ideas, ~{d_claims} claims)"
    )
    try:
        raw = input("Detail [concise/standard/detailed, Enter for standard]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return "standard"
    mapping: dict[str, NoteDetailLevel] = {
        "1": "concise",
        "concise": "concise",
        "2": "standard",
        "standard": "standard",
        "": "standard",
        "3": "detailed",
        "detailed": "detailed",
    }
    return mapping.get(raw, "standard")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tattva-run", description=__doc__)
    parser.add_argument("transcript", type=Path, help="cached gateway transcript JSON file")
    parser.add_argument(
        "--mode",
        choices=["baseline", "verified", "ab"],
        default="verified",
        help="baseline (A), verified (B via LangGraph), or ab (both)",
    )
    parser.add_argument("--chroma-dir", type=Path, default=Path("data/chroma"))
    parser.add_argument("--collection", default="tattva_passages")
    parser.add_argument("--checkpoint-dir", type=Path, default=Path(DEFAULT_CHECKPOINT_DIR))
    parser.add_argument("--langgraph-db", type=Path, default=Path(DEFAULT_LANGGRAPH_DB))
    parser.add_argument("--model", default=None, help="generator model override")
    parser.add_argument("--judge-model", default=None, help="judge model override")
    parser.add_argument("--max-words", type=int, default=120, help="passage chunk size")
    parser.add_argument("--overlap-words", type=int, default=20, help="passage chunk overlap")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--judge-workers", type=int, default=3, help="concurrent judge workers")
    parser.add_argument("--out-dir", type=Path, default=Path("outputs"))
    parser.add_argument(
        "--detail",
        choices=["concise", "standard", "detailed"],
        default=None,
        help="note length preset scaled by video duration (prompts interactively if omitted)",
    )
    parser.add_argument(
        "--max-minutes",
        type=float,
        default=DEFAULT_MAX_MINUTES,
        help="refuse longer videos before any LLM call (cost guardrail; 0 disables)",
    )
    parser.add_argument("--force", action="store_true", help="run even over --max-minutes")
    parser.add_argument(
        "--publish-gdrive",
        action="store_true",
        help="upload the final Markdown note as a native Google Doc (uses .env credentials)",
    )
    args = parser.parse_args(argv)

    try:
        transcript = Transcript.model_validate_json(args.transcript.read_text(encoding="utf-8"))
    except (OSError, ValidationError, ValueError) as exc:
        print(f"Unable to load transcript JSON: {exc}", file=sys.stderr)
        return 2

    try:
        check_length(transcript, max_minutes=args.max_minutes, force=args.force)
    except RunLimitError as exc:
        print(f"Refusing to run: {exc}", file=sys.stderr)
        return 2

    detail: NoteDetailLevel = args.detail or _prompt_detail_level(transcript.duration_seconds)
    estimate = estimate_ab_run(transcript, detail=detail, top_k=args.top_k)
    print(f"estimate (A+B upper bound): {estimate.line()}", file=sys.stderr)

    try:
        gen_client = LiteLLMClient.from_env(model=args.model)
        judge_client = LiteLLMClient.from_env(role="judge", model=args.judge_model)
    except ValueError as exc:
        print(f"Model configuration error: {exc}", file=sys.stderr)
        return 2
    gen_effort = getattr(gen_client, "reasoning_effort", None)
    judge_effort = getattr(judge_client, "reasoning_effort", None)
    print(
        f"generator={gen_client.model} (effort={gen_effort or 'default'}) "
        f"judge={judge_client.model} (effort={judge_effort or 'default'}) "
        f"detail={detail}",
        file=sys.stderr,
    )
    if gen_client.model == judge_client.model:
        print(
            "Warning: generator and judge use the same model; scores may be self-biased.",
            file=sys.stderr,
        )

    gdrive_pub = GoogleDrivePublisher.from_env() if args.publish_gdrive else None
    publisher = MarkdownPublisher()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    conn = None
    try:
        checkpointer, conn = create_sqlite_checkpointer(args.langgraph_db)
        with ChromaPassageStore(args.chroma_dir, collection_name=args.collection) as store:
            passages, reindexed = PassageIndexer(
                max_words=args.max_words, overlap_words=args.overlap_words
            ).load_or_index(transcript, store)
            if reindexed:
                print(
                    f"Indexed {len(passages)} passages for {transcript.video_id} "
                    f"(sha256={transcript.content_sha256[:12]}) in {args.chroma_dir}",
                    file=sys.stderr,
                )

            pipeline = TattvaPipeline(
                generator=NotesGenerator(
                    gen_client,
                    checkpoint_store=SectionCheckpointStore(args.checkpoint_dir),
                    default_detail=detail,
                ),
                retriever=EvidenceRetriever(store, top_k=args.top_k),
                evaluator=NotesEvaluator(judge_client, max_workers=args.judge_workers),
                reviser=NoteReviser(gen_client),
                publisher=publisher,
                gdrive_publisher=gdrive_pub,
                checkpointer=checkpointer,
            )

            vid = transcript.video_id
            chunking = {"max_words": args.max_words, "overlap_words": args.overlap_words}
            if args.mode in ("baseline", "verified"):
                if args.mode == "baseline":
                    arm, state = "baseline_a", pipeline.run_baseline_a(transcript, passages)
                else:
                    arm, state = "pipeline_b", pipeline.run_pipeline_b(transcript, passages)
                record = write_arm(args.out_dir, transcript, arm, dict(state))
                ev = state["evaluation"]
                write_run_metadata(
                    args.out_dir,
                    transcript=transcript,
                    mode=args.mode,
                    detail=detail,
                    pipeline=pipeline,
                    incomplete=ev.evaluation_incomplete,
                    arms={arm: record},
                    chunking=chunking,
                    extra={"langgraph_thread_id": state.get("thread_id")},
                )
                label = "Baseline A" if arm == "baseline_a" else "Pipeline B"
                revisions = (
                    f"revisions={state['revision_count']}, " if arm == "pipeline_b" else ""
                )
                print(
                    f"[{label}] {vid}: {revisions}groundedness={ev.groundedness:.1%}, "
                    f"attribution={ev.attribution_accuracy:.1%}, gate={ev.passed_gate}"
                )
                if state.get("gdrive_result") is not None:
                    gd = state["gdrive_result"]
                    print(f"[Google Drive] {gd.action}: {gd.title} ({gd.file_id})")
                elif "publish:gdrive_skipped_incomplete_evaluation" in state.get("audit_log", []):
                    print(
                        "[Google Drive] skipped: some items could not be checked by the judge; "
                        "re-run before sharing.",
                        file=sys.stderr,
                    )
            else:
                result = run_video_ab(
                    pipeline,
                    transcript,
                    passages,
                    args.out_dir,
                    detail=detail,
                    chunking=chunking,
                )
                if result.ab is None:
                    saved = " (Baseline A saved)" if result.status == "baseline_only" else ""
                    print(
                        f"Pipeline failed at {result.error_stage}: {result.error}{saved}",
                        file=sys.stderr,
                    )
                    return 3
                ab = result.ab
                print(
                    f"[A/B] {vid}: groundedness {ab.baseline_groundedness:.1%} -> "
                    f"{ab.verified_groundedness:.1%} ({ab.groundedness_delta:+.1%}) | "
                    f"attribution {ab.baseline_attribution:.1%} -> "
                    f"{ab.verified_attribution:.1%} ({ab.attribution_delta:+.1%}) | "
                    f"fixed={len(ab.fixed_item_ids)} regressed={len(ab.regressed_item_ids)} "
                    f"flagged={len(ab.flagged_item_ids)}"
                )
    except (LLMError, DrivePublishError, ValueError) as exc:
        print(f"Pipeline failed: {exc}", file=sys.stderr)
        return 3
    finally:
        if conn is not None:
            conn.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
