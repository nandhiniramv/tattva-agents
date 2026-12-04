"""CLI: ``tattva-coverage init``, ``score`` (one note) and ``score-dir`` (a benchmark run)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pydantic import ValidationError

from tattva.evaluation.coverage import (
    KeyIdeaCoverageEvaluator,
    VideoAnnotation,
    generate_annotation_templates,
)
from tattva.llm.client import LiteLLMClient, LLMError
from tattva.notes.models import StructuredNote


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tattva-coverage", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    init_p = sub.add_parser("init", help="generate golden annotation JSON templates")
    init_p.add_argument("--transcripts-dir", type=Path, default=Path("data/cache/transcripts"))
    init_p.add_argument("--out-dir", type=Path, default=Path("data/benchmarks/annotations"))
    init_p.add_argument("--overwrite", action="store_true")

    score_p = sub.add_parser("score", help="score Key-idea coverage against human annotation")
    score_p.add_argument("note", type=Path, help="StructuredNote JSON file (e.g. *.draft.json)")
    score_p.add_argument("--annotation", type=Path, required=True, help="VideoAnnotation JSON")
    score_p.add_argument("--judge-model", default=None)
    score_p.add_argument("--format", choices=["summary", "json"], default="summary")
    score_p.add_argument("--out", type=Path, default=None)

    dir_p = sub.add_parser(
        "score-dir",
        help="score every <id>.baseline_a.json / <id>.verified.json in a run directory",
    )
    dir_p.add_argument("--notes-dir", type=Path, required=True)
    dir_p.add_argument(
        "--annotations-dir", type=Path, default=Path("data/benchmarks/annotations")
    )
    dir_p.add_argument("--judge-model", default=None)

    args = parser.parse_args(argv)

    if args.command == "init":
        written = generate_annotation_templates(
            transcripts_dir=args.transcripts_dir,
            out_dir=args.out_dir,
            overwrite=args.overwrite,
        )
        print(f"Created {len(written)} annotation template(s) in {args.out_dir}")
        return 0

    if args.command == "score-dir":
        return _score_dir(args)

    try:
        note = StructuredNote.model_validate_json(args.note.read_text(encoding="utf-8"))
        annotation = VideoAnnotation.model_validate_json(
            args.annotation.read_text(encoding="utf-8")
        )
    except (OSError, ValidationError, ValueError) as exc:
        print(f"Unable to load note or annotation JSON: {exc}", file=sys.stderr)
        return 2

    try:
        judge = (
            LiteLLMClient(model=args.judge_model)
            if args.judge_model
            else LiteLLMClient.from_env(role="judge")
        )
    except ValueError as exc:
        print(f"Model configuration error: {exc}", file=sys.stderr)
        return 2
    evaluator = KeyIdeaCoverageEvaluator(judge)
    try:
        report = evaluator.evaluate(note, annotation)
    except (LLMError, ValueError) as exc:
        print(f"Coverage evaluation failed: {exc}", file=sys.stderr)
        return 3

    if args.format == "json":
        output = report.model_dump_json(indent=2)
    else:
        status = "PASS" if report.meets_target else "BELOW_TARGET"
        lines = [
            f"# Key-Idea Coverage: {report.video_id} ({status})",
            (
                f"Coverage: {report.key_idea_coverage:.1%} "
                f"({report.captured_count}/{report.total_golden_ideas}) | "
                f"Judge: {report.judge_model}"
            ),
            "",
        ]
        for item in report.items:
            tag = "CAPTURED" if item.captured else "MISSED"
            match = f" -> {item.matched_item_id}" if item.matched_item_id else ""
            lines.append(f"- [{tag}] {item.golden_id}{match}: {item.golden_idea}")
            lines.append(f"  Rationale: {item.rationale}")
        output = "\n".join(lines)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(output, encoding="utf-8")
        print(
            f"wrote {args.out} (coverage={report.key_idea_coverage:.1%}, "
            f"captured={report.captured_count}/{report.total_golden_ideas})"
        )
    else:
        print(output)
    return 0


def _score_dir(args: argparse.Namespace) -> int:
    """Score both arms per video; skip videos whose annotation has no filled key ideas."""
    try:
        judge = (
            LiteLLMClient(model=args.judge_model)
            if args.judge_model
            else LiteLLMClient.from_env(role="judge")
        )
    except ValueError as exc:
        print(f"Model configuration error: {exc}", file=sys.stderr)
        return 2
    evaluator = KeyIdeaCoverageEvaluator(judge)

    rows: list[str] = []
    skipped: list[str] = []
    failed = 0
    for ann_path in sorted(args.annotations_dir.glob("*.json")):
        annotation = VideoAnnotation.model_validate_json(ann_path.read_text(encoding="utf-8"))
        vid = annotation.video_id
        arms = {
            arm: args.notes_dir / f"{vid}.{arm}.json" for arm in ("baseline_a", "verified")
        }
        if not any(p.is_file() for p in arms.values()):
            continue
        if not any(g.idea.strip() for g in annotation.key_ideas):
            skipped.append(vid)
            continue
        cells: list[str] = []
        for arm, note_path in arms.items():
            if not note_path.is_file():
                cells.append("—")
                continue
            try:
                note = StructuredNote.model_validate_json(note_path.read_text(encoding="utf-8"))
                report = evaluator.evaluate(note, annotation)
            except (LLMError, ValidationError, ValueError) as exc:
                print(f"{vid} {arm}: coverage failed: {exc}", file=sys.stderr)
                cells.append("error")
                failed += 1
                continue
            out = args.notes_dir / f"{vid}.{arm}.coverage.json"
            out.write_text(report.model_dump_json(indent=2), encoding="utf-8")
            cells.append(
                f"{report.captured_count}/{report.total_golden_ideas} "
                f"({report.key_idea_coverage:.1%})"
            )
        rows.append(f"| `{vid}` | {cells[0]} | {cells[1]} |")

    lines = [
        "# Key-idea coverage",
        "",
        f"Judge: `{judge.model}`",
        "",
        "| Video | Baseline A | Pipeline B |",
        "|---|---:|---:|",
        *rows,
    ]
    if skipped:
        lines += ["", "Skipped (annotation not filled): " + ", ".join(f"`{v}`" for v in skipped)]
    summary = args.notes_dir / "coverage_summary.md"
    summary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {summary} ({len(rows)} scored, {len(skipped)} skipped)")
    return 3 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
