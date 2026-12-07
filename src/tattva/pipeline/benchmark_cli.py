"""CLI: ``tattva-benchmark <transcripts_dir_or_files>`` — A/B over many videos.

Each run gets fresh, run-scoped state by default (Chroma, LangGraph SQLite and section
checkpoints all live under ``--out-dir``), saves Baseline A before Pipeline B, records
per-video failures instead of stopping, and writes one combined A/B table.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean

from pydantic import ValidationError

from tattva.evaluation.evaluator import NotesEvaluator
from tattva.evaluation.retriever import EvidenceRetriever
from tattva.gateway.models import Transcript
from tattva.indexing.chroma import ChromaPassageStore
from tattva.indexing.passages import PassageIndexer
from tattva.llm.client import LiteLLMClient
from tattva.notes.checkpoints import SectionCheckpointStore
from tattva.notes.generator import NotesGenerator
from tattva.notes.prompts import NoteDetailLevel
from tattva.pipeline.benchmark import render_ab_summary_markdown
from tattva.pipeline.graph import TattvaPipeline, create_sqlite_checkpointer, new_run_id
from tattva.pipeline.limits import DEFAULT_MAX_MINUTES, RunLimitError, check_length, estimate_ab_run
from tattva.pipeline.reviser import NoteReviser
from tattva.pipeline.runner import VideoRunResult, run_video_ab
from tattva.publishing.markdown import MarkdownPublisher


def _collect_transcripts(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for path in paths:
        files.extend(sorted(path.glob("*.json")) if path.is_dir() else [path])
    return files


def _pct(value: float) -> str:
    return f"{value:.1%}"


def render_benchmark_markdown(results: list[VideoRunResult], config: dict) -> str:
    """Combined A/B table, cross-video means, and operational reliability."""
    completed = [r for r in results if r.ab is not None]
    reports = [r.ab for r in completed if r.ab is not None]
    total = len(results)
    lines = [
        "# Tattva benchmark: Baseline A vs. Pipeline B",
        "",
        f"- Generator: `{config['generator_model']}` "
        f"(effort `{config.get('generator_reasoning_effort') or 'default'}`) · "
        f"Judge: `{config['judge_model']}` "
        f"(effort `{config.get('judge_reasoning_effort') or 'default'}`) · "
        f"Detail: `{config['detail']}` · Run: `{config['run_id']}`",
        f"- Videos: {total} · Completed A/B: {len(completed)} "
        f"· Operational reliability: {_pct(len(completed) / total) if total else 'n/a'}",
        "",
    ]
    if reports:
        lines.append(render_ab_summary_markdown(reports).split("\n", 2)[2].rstrip())
        lines += [
            "",
            "## Cross-video means (completed videos)",
            "",
            "| Metric | Baseline A | Pipeline B |",
            "|---|---:|---:|",
            f"| Groundedness | {_pct(mean(r.baseline_groundedness for r in reports))} "
            f"| {_pct(mean(r.verified_groundedness for r in reports))} |",
            f"| Citation accuracy | {_pct(mean(r.baseline_attribution for r in reports))} "
            f"| {_pct(mean(r.verified_attribution for r in reports))} |",
            "| Citations per assertion "
            f"| {_pct(mean(r.baseline_assertion_citation_accuracy for r in reports))} "
            f"| {_pct(mean(r.verified_assertion_citation_accuracy for r in reports))} |",
            "| Unsupported assertions "
            f"| {_pct(mean(r.baseline_unsupported_assertion_rate for r in reports))} "
            f"| {_pct(mean(r.verified_unsupported_assertion_rate for r in reports))} |",
            "| Not fully supported assertions "
            f"| {_pct(mean(r.baseline_not_fully_supported_assertion_rate for r in reports))} "
            f"| {_pct(mean(r.verified_not_fully_supported_assertion_rate for r in reports))} |",
            "| Quality gate pass (≤1 item flagged) "
            f"| {sum(r.baseline_passed_gate for r in reports)}/{len(reports)} "
            f"| {sum(r.verified_passed_gate for r in reports)}/{len(reports)} |",
            "| Strict gate pass (every item) "
            f"| {sum(r.baseline_passed_strict_gate for r in reports)}/{len(reports)} "
            f"| {sum(r.verified_passed_strict_gate for r in reports)}/{len(reports)} |",
            "",
            f"Fixed items: {sum(len(r.fixed_item_ids) for r in reports)} · "
            f"Regressed: {sum(len(r.regressed_item_ids) for r in reports)} · "
            f"Flagged: {sum(len(r.flagged_item_ids) for r in reports)}",
        ]
    failures = [r for r in results if r.status != "completed"]
    if failures:
        lines += ["", "## Failures", "", "| Video | Status | Stage | Error |", "|---|---|---|---|"]
        for r in failures:
            err = (r.error or "").replace("|", "\\|").replace("\n", " ")[:200]
            lines.append(f"| `{r.video_id}` | {r.status} | {r.error_stage} | {err} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tattva-benchmark", description=__doc__)
    parser.add_argument(
        "inputs",
        type=Path,
        nargs="+",
        help="transcript JSON files and/or directories of them",
    )
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--detail", choices=["concise", "standard", "detailed"], default="standard")
    parser.add_argument("--model", default=None, help="generator model (default: TATTVA_LLM_MODEL)")
    parser.add_argument(
        "--judge-model", default=None, help="judge model (default: TATTVA_JUDGE_MODEL)"
    )
    parser.add_argument("--judge-workers", type=int, default=3)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--max-words", type=int, default=120)
    parser.add_argument("--overlap-words", type=int, default=20)
    parser.add_argument("--chroma-dir", type=Path, default=None, help="default: <out-dir>/chroma")
    parser.add_argument(
        "--langgraph-db", type=Path, default=None, help="default: <out-dir>/langgraph.sqlite"
    )
    parser.add_argument(
        "--checkpoint-dir",
        type=Path,
        default=None,
        help="section-note checkpoints (default: <out-dir>/section_checkpoints)",
    )
    parser.add_argument(
        "--max-minutes",
        type=float,
        default=DEFAULT_MAX_MINUTES,
        help="refuse the run if any video is longer (checked before any LLM call; 0 disables)",
    )
    parser.add_argument("--force", action="store_true", help="run even over --max-minutes")
    parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="skip videos whose <id>.ab_report.json already exists in --out-dir (resume)",
    )
    args = parser.parse_args(argv)

    files = _collect_transcripts(args.inputs)
    if not files:
        print("No transcript JSON files found.", file=sys.stderr)
        return 2

    # Cost guardrail: check every video's length and print the run's size before spending.
    over_limit: list[str] = []
    total_gen = total_judge = total_tokens = 0
    for path in files:
        try:
            t = Transcript.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, ValidationError, ValueError):
            continue  # reported as a load failure in the main loop
        est = estimate_ab_run(t, detail=args.detail, top_k=args.top_k)
        total_gen += est.generator_calls
        total_judge += est.judge_calls
        total_tokens += est.approx_input_tokens
        try:
            check_length(t, max_minutes=args.max_minutes, force=args.force)
        except RunLimitError as exc:
            over_limit.append(str(exc))
    if over_limit:
        print("Refusing to run:\n  " + "\n  ".join(over_limit), file=sys.stderr)
        return 2
    print(
        f"estimate (A+B upper bound, {len(files)} file(s)): ≤{total_gen} generator + "
        f"≤{total_judge} judge calls · ~{total_tokens / 1e6:.1f}M input tokens",
        file=sys.stderr,
    )

    try:
        gen_client = LiteLLMClient.from_env(model=args.model)
        judge_client = LiteLLMClient.from_env(role="judge", model=args.judge_model)
    except ValueError as exc:
        print(f"Model configuration error: {exc}", file=sys.stderr)
        return 2
    gen_effort = getattr(gen_client, "reasoning_effort", None)
    judge_effort = getattr(judge_client, "reasoning_effort", None)
    if gen_client.model == judge_client.model:
        print(
            "Warning: generator and judge use the same model; scores may be self-biased.",
            file=sys.stderr,
        )

    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    chroma_dir = args.chroma_dir or out_dir / "chroma"
    langgraph_db = args.langgraph_db or out_dir / "langgraph.sqlite"
    checkpoint_dir = args.checkpoint_dir or out_dir / "section_checkpoints"
    detail: NoteDetailLevel = args.detail
    chunking = {"max_words": args.max_words, "overlap_words": args.overlap_words}
    run_id = new_run_id()
    config = {
        "run_id": run_id,
        "started_at": datetime.now(UTC).isoformat(),
        "generator_model": gen_client.model,
        "judge_model": judge_client.model,
        "generator_reasoning_effort": gen_effort,
        "judge_reasoning_effort": judge_effort,
        "detail": detail,
        "judge_workers": args.judge_workers,
        "top_k": args.top_k,
        "chunking": chunking,
        "max_minutes": None if args.force else args.max_minutes,
        "chroma_dir": str(chroma_dir),
        "langgraph_db": str(langgraph_db),
        "checkpoint_dir": str(checkpoint_dir),
    }
    print(
        f"[benchmark {run_id}] {len(files)} video(s) · generator={gen_client.model} "
        f"(effort={gen_effort or 'default'}) judge={judge_client.model} "
        f"(effort={judge_effort or 'default'}) detail={detail} -> {out_dir}",
        file=sys.stderr,
    )

    results: list[VideoRunResult] = []
    checkpointer, conn = create_sqlite_checkpointer(langgraph_db)
    try:
        with ChromaPassageStore(chroma_dir) as store:
            pipeline = TattvaPipeline(
                generator=NotesGenerator(
                    gen_client,
                    checkpoint_store=SectionCheckpointStore(checkpoint_dir),
                    default_detail=detail,
                ),
                retriever=EvidenceRetriever(store, top_k=args.top_k),
                evaluator=NotesEvaluator(judge_client, max_workers=args.judge_workers),
                reviser=NoteReviser(gen_client),
                publisher=MarkdownPublisher(),
                checkpointer=checkpointer,
            )
            indexer = PassageIndexer(**chunking)
            for i, path in enumerate(files, start=1):
                try:
                    transcript = Transcript.model_validate_json(path.read_text(encoding="utf-8"))
                except (OSError, ValidationError, ValueError) as exc:
                    results.append(
                        VideoRunResult(
                            video_id=path.stem,
                            status="failed",
                            error_stage="load_transcript",
                            error=f"{type(exc).__name__}: {exc}",
                            run_id=run_id,
                            wall_clock_seconds=0.0,
                        )
                    )
                    continue
                vid = transcript.video_id
                if args.skip_existing and (out_dir / f"{vid}.ab_report.json").is_file():
                    print(f"[{i}/{len(files)}] {vid}: skipped (exists)", file=sys.stderr)
                    continue
                passages, _ = indexer.load_or_index(transcript, store)
                result = run_video_ab(
                    pipeline,
                    transcript,
                    passages,
                    out_dir,
                    detail=detail,
                    chunking=chunking,
                    run_id=f"{run_id}-{vid}",
                )
                results.append(result)
                if result.fatal:
                    done = sorted(
                        p.name.removesuffix(".ab_report.json")
                        for p in out_dir.glob("*.ab_report.json")
                    )
                    not_done = [f.stem for f in files[i - 1 :] if f.stem not in done]
                    print(
                        f"[{i}/{len(files)}] {vid}: stopped at {result.error_stage}: "
                        f"{result.error}\n\nStopping the benchmark: this is an account-level "
                        "error (credit, API key or permission), so the remaining videos would "
                        f"fail the same way.\n  Completed: {', '.join(done) or 'none'}\n"
                        f"  Not finished: {', '.join(not_done)}\n"
                        "  Fix the account, then rerun the same command with --skip-existing "
                        "to resume.",
                        file=sys.stderr,
                    )
                    break
                if result.ab is not None:
                    ab = result.ab
                    print(
                        f"[{i}/{len(files)}] {vid}: groundedness "
                        f"{ab.baseline_groundedness:.1%} -> {ab.verified_groundedness:.1%} | "
                        f"citations {ab.baseline_attribution:.1%} -> "
                        f"{ab.verified_attribution:.1%} | {result.wall_clock_seconds:.0f}s",
                        file=sys.stderr,
                    )
                else:
                    print(
                        f"[{i}/{len(files)}] {vid}: {result.status} at "
                        f"{result.error_stage}: {result.error}",
                        file=sys.stderr,
                    )
    finally:
        conn.close()

    config["finished_at"] = datetime.now(UTC).isoformat()
    (out_dir / "benchmark_summary.json").write_text(
        json.dumps(
            {"config": config, "results": [r.model_dump(mode="json") for r in results]},
            indent=2,
        ),
        encoding="utf-8",
    )
    (out_dir / "benchmark_summary.md").write_text(
        render_benchmark_markdown(results, config), encoding="utf-8"
    )
    print(f"wrote {out_dir / 'benchmark_summary.md'}", file=sys.stderr)
    return 0 if all(r.status == "completed" for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
