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
from tattva.pipeline.benchmark import render_ab_summary_markdown, run_ab_comparison
from tattva.pipeline.graph import (
    DEFAULT_LANGGRAPH_DB,
    TattvaPipeline,
    create_sqlite_checkpointer,
)
from tattva.pipeline.reviser import NoteReviser
from tattva.publishing.gdrive import DrivePublishError, GoogleDrivePublisher
from tattva.publishing.markdown import MarkdownPublisher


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
    parser.add_argument("--out-dir", type=Path, default=Path("outputs"))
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
                ),
                retriever=EvidenceRetriever(store, top_k=args.top_k),
                evaluator=NotesEvaluator(judge_client),
                reviser=NoteReviser(gen_client),
                publisher=publisher,
                gdrive_publisher=gdrive_pub,
                checkpointer=checkpointer,
            )

            vid = transcript.video_id
            if args.mode == "baseline":
                state_a = pipeline.run_baseline_a(transcript, passages)
                (args.out_dir / f"{vid}.baseline_a.md").write_text(
                    state_a["published_markdown"], encoding="utf-8"
                )
                (args.out_dir / f"{vid}.baseline_a.eval.json").write_text(
                    state_a["evaluation"].model_dump_json(indent=2), encoding="utf-8"
                )
                ev = state_a["evaluation"]
                print(
                    f"[Baseline A] {vid}: groundedness={ev.groundedness:.1%}, "
                    f"attribution={ev.attribution_accuracy:.1%}, gate={ev.passed_gate}"
                )
            elif args.mode == "verified":
                state_b = pipeline.run_pipeline_b(transcript, passages)
                (args.out_dir / f"{vid}.verified.md").write_text(
                    state_b["published_markdown"], encoding="utf-8"
                )
                (args.out_dir / f"{vid}.verified.eval.json").write_text(
                    state_b["evaluation"].model_dump_json(indent=2), encoding="utf-8"
                )
                ev = state_b["evaluation"]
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
                (args.out_dir / f"{vid}.baseline_a.md").write_text(
                    state_a["published_markdown"], encoding="utf-8"
                )
                (args.out_dir / f"{vid}.baseline_a.eval.json").write_text(
                    state_a["evaluation"].model_dump_json(indent=2), encoding="utf-8"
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
