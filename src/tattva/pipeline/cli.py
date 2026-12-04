"""CLI: ``tattva-run <transcript.json>`` (Baseline A, Pipeline B, or A/B comparison)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from tattva.evaluation.evaluator import JUDGE_PROMPT_VERSION, NotesEvaluator
from tattva.evaluation.retriever import EvidenceRetriever
from tattva.gateway.models import Transcript
from tattva.indexing.chroma import ChromaPassageStore
from tattva.indexing.passages import PassageIndexer
from tattva.llm.client import LiteLLMClient, LLMError
from tattva.notes.checkpoints import DEFAULT_CHECKPOINT_DIR, SectionCheckpointStore
from tattva.notes.generator import NotesGenerator
from tattva.notes.prompts import PROMPT_VERSION, NoteDetailLevel, resolve_note_budget
from tattva.pipeline.benchmark import render_ab_summary_markdown, run_ab_comparison
from tattva.pipeline.graph import (
    DEFAULT_LANGGRAPH_DB,
    TattvaPipeline,
    create_sqlite_checkpointer,
)
from tattva.pipeline.reviser import NoteReviser
from tattva.publishing.gdrive import DrivePublishError, GoogleDrivePublisher
from tattva.publishing.markdown import MarkdownPublisher


def _write_run_metadata(
    out_dir: Path,
    *,
    transcript: Transcript,
    mode: str,
    detail: NoteDetailLevel,
    pipeline: TattvaPipeline,
    arms: dict[str, dict[str, object]],
    incomplete: bool,
) -> None:
    cfg = pipeline.generator.section_config
    payload = {
        "video_id": transcript.video_id,
        "transcript_sha256": transcript.content_sha256,
        "mode": mode,
        "detail": detail,
        "generator_model": pipeline.generator.llm_client.model,
        "judge_model": pipeline.evaluator.llm_client.model,
        "generator_prompt_version": PROMPT_VERSION,
        "judge_prompt_version": JUDGE_PROMPT_VERSION,
        "merge_settings": {
            "target_duration_seconds": cfg.target_duration_seconds,
            "synthesis_input_tokens": cfg.synthesis_input_tokens,
            "synthesis_output_tokens": cfg.synthesis_output_tokens,
            "max_items_per_section": cfg.max_items_per_section,
        },
        "judge_settings": {
            "max_workers": pipeline.evaluator.max_workers,
            "max_transient_retries": pipeline.evaluator.max_transient_retries,
            "top_k": pipeline.retriever.top_k,
        },
        "incomplete": incomplete,
        "arms": arms,
    }
    (out_dir / f"{transcript.video_id}.run_metadata.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )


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
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--judge-workers", type=int, default=3, help="concurrent judge workers")
    parser.add_argument("--out-dir", type=Path, default=Path("outputs"))
    parser.add_argument(
        "--detail",
        choices=["concise", "standard", "detailed"],
        default=None,
        help="note length preset scaled by video duration (prompts interactively if omitted)",
    )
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

    detail: NoteDetailLevel = args.detail or _prompt_detail_level(transcript.duration_seconds)

    gen_client = LiteLLMClient(model=args.model) if args.model else LiteLLMClient.from_env()
    judge_client = (
        LiteLLMClient(model=args.judge_model)
        if args.judge_model
        else LiteLLMClient.from_env(role="judge")
    )

    gdrive_pub = GoogleDrivePublisher.from_env() if args.publish_gdrive else None
    publisher = MarkdownPublisher()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    conn = None
    try:
        checkpointer, conn = create_sqlite_checkpointer(args.langgraph_db)
        with ChromaPassageStore(args.chroma_dir, collection_name=args.collection) as store:
            passages = store.get_video_passages(transcript.video_id)
            if not passages:
                passages = PassageIndexer().index(transcript, store)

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
            if args.mode == "baseline":
                state_a = pipeline.run_baseline_a(transcript, passages)
                (args.out_dir / f"{vid}.baseline_a.json").write_text(
                    state_a["final_note"].model_dump_json(indent=2), encoding="utf-8"
                )
                (args.out_dir / f"{vid}.baseline_a.md").write_text(
                    state_a["published_markdown"], encoding="utf-8"
                )
                (args.out_dir / f"{vid}.baseline_a.eval.json").write_text(
                    state_a["evaluation"].model_dump_json(indent=2), encoding="utf-8"
                )
                ev = state_a["evaluation"]
                _write_run_metadata(
                    args.out_dir,
                    transcript=transcript,
                    mode=args.mode,
                    detail=detail,
                    pipeline=pipeline,
                    incomplete=ev.evaluation_incomplete,
                    arms={
                        "baseline_a": {
                            "note_json": f"{vid}.baseline_a.json",
                            "eval_json": f"{vid}.baseline_a.eval.json",
                            "markdown": f"{vid}.baseline_a.md",
                            "evaluation_incomplete": ev.evaluation_incomplete,
                            "scored_items_count": ev.scored_items_count,
                            "expected_items": ev.expected_items,
                            "failed_items_count": ev.failed_items_count,
                            "passed_gate": ev.passed_gate,
                        }
                    },
                )
                print(
                    f"[Baseline A] {vid}: groundedness={ev.groundedness:.1%}, "
                    f"attribution={ev.attribution_accuracy:.1%}, gate={ev.passed_gate}"
                )
            elif args.mode == "verified":
                state_b = pipeline.run_pipeline_b(transcript, passages)
                (args.out_dir / f"{vid}.verified.json").write_text(
                    state_b["final_note"].model_dump_json(indent=2), encoding="utf-8"
                )
                (args.out_dir / f"{vid}.verified.md").write_text(
                    state_b["published_markdown"], encoding="utf-8"
                )
                (args.out_dir / f"{vid}.verified.eval.json").write_text(
                    state_b["evaluation"].model_dump_json(indent=2), encoding="utf-8"
                )
                ev = state_b["evaluation"]
                _write_run_metadata(
                    args.out_dir,
                    transcript=transcript,
                    mode=args.mode,
                    detail=detail,
                    pipeline=pipeline,
                    incomplete=ev.evaluation_incomplete,
                    arms={
                        "pipeline_b": {
                            "note_json": f"{vid}.verified.json",
                            "eval_json": f"{vid}.verified.eval.json",
                            "markdown": f"{vid}.verified.md",
                            "evaluation_incomplete": ev.evaluation_incomplete,
                            "scored_items_count": ev.scored_items_count,
                            "expected_items": ev.expected_items,
                            "failed_items_count": ev.failed_items_count,
                            "passed_gate": ev.passed_gate,
                        }
                    },
                )
                print(
                    f"[Pipeline B] {vid}: revisions={state_b['revision_count']}, "
                    f"groundedness={ev.groundedness:.1%}, "
                    f"attribution={ev.attribution_accuracy:.1%}, gate={ev.passed_gate}"
                )
                if state_b.get("gdrive_result") is not None:
                    gd = state_b["gdrive_result"]
                    print(f"[Google Drive] {gd.action}: {gd.title} ({gd.file_id})")
            else:
                state_a, state_b, ab = run_ab_comparison(pipeline, transcript, passages)
                (args.out_dir / f"{vid}.baseline_a.json").write_text(
                    state_a["final_note"].model_dump_json(indent=2), encoding="utf-8"
                )
                (args.out_dir / f"{vid}.baseline_a.md").write_text(
                    state_a["published_markdown"], encoding="utf-8"
                )
                (args.out_dir / f"{vid}.baseline_a.eval.json").write_text(
                    state_a["evaluation"].model_dump_json(indent=2), encoding="utf-8"
                )
                (args.out_dir / f"{vid}.verified.json").write_text(
                    state_b["final_note"].model_dump_json(indent=2), encoding="utf-8"
                )
                (args.out_dir / f"{vid}.verified.md").write_text(
                    state_b["published_markdown"], encoding="utf-8"
                )
                (args.out_dir / f"{vid}.verified.eval.json").write_text(
                    state_b["evaluation"].model_dump_json(indent=2), encoding="utf-8"
                )
                (args.out_dir / f"{vid}.ab_report.json").write_text(
                    ab.model_dump_json(indent=2), encoding="utf-8"
                )
                (args.out_dir / f"{vid}.ab_summary.md").write_text(
                    render_ab_summary_markdown([ab]), encoding="utf-8"
                )
                ev_a = state_a["evaluation"]
                ev_b = state_b["evaluation"]
                _write_run_metadata(
                    args.out_dir,
                    transcript=transcript,
                    mode=args.mode,
                    detail=detail,
                    pipeline=pipeline,
                    incomplete=ev_a.evaluation_incomplete or ev_b.evaluation_incomplete,
                    arms={
                        "baseline_a": {
                            "note_json": f"{vid}.baseline_a.json",
                            "eval_json": f"{vid}.baseline_a.eval.json",
                            "markdown": f"{vid}.baseline_a.md",
                            "evaluation_incomplete": ev_a.evaluation_incomplete,
                            "scored_items_count": ev_a.scored_items_count,
                            "expected_items": ev_a.expected_items,
                            "failed_items_count": ev_a.failed_items_count,
                            "passed_gate": ev_a.passed_gate,
                        },
                        "pipeline_b": {
                            "note_json": f"{vid}.verified.json",
                            "eval_json": f"{vid}.verified.eval.json",
                            "markdown": f"{vid}.verified.md",
                            "evaluation_incomplete": ev_b.evaluation_incomplete,
                            "scored_items_count": ev_b.scored_items_count,
                            "expected_items": ev_b.expected_items,
                            "failed_items_count": ev_b.failed_items_count,
                            "passed_gate": ev_b.passed_gate,
                        },
                    },
                )
                print(
                    f"[A/B] {vid}: groundedness {ab.baseline_groundedness:.1%} -> "
                    f"{ab.verified_groundedness:.1%} ({ab.groundedness_delta:+.1%}) | "
                    f"attribution {ab.baseline_attribution:.1%} -> "
                    f"{ab.verified_attribution:.1%} ({ab.attribution_delta:+.1%}) | "
                    f"fixed={len(ab.fixed_item_ids)} regressed={len(ab.regressed_item_ids)} "
                    f"flagged={len(ab.flagged_item_ids)}"
                )
                if state_b.get("gdrive_result") is not None:
                    gd = state_b["gdrive_result"]
                    print(f"[Google Drive] {gd.action}: {gd.title} ({gd.file_id})")
    except (LLMError, DrivePublishError, ValueError) as exc:
        print(f"Pipeline failed: {exc}", file=sys.stderr)
        return 3
    finally:
        if conn is not None:
            conn.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
