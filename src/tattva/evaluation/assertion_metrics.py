"""Assertion-level rates computed from saved judge verdicts.

The item-level ``unsupported_claim_rate`` only counts attributed claims whose whole-item
verdict is ``unsupported``/``contradicted``. The judge rarely gives a whole item that
verdict, so it reads 0% for almost every note. Each judged item already stores its atomic
``assertions`` with their own status, so the rates below are recomputed from those.

``assertion_citation_accuracy`` is the partial-credit view of citations. Item-level
citation accuracy fails a key idea or claim when any one of its assertions is backed only
by an uncited passage; human labellers judged the statement as a whole and agreed with the
judge on only 48% of citation calls. This rate counts each idea/claim assertion whose cited
passages support it (summaries have no citations and are left out).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

from tattva.evaluation.models import EvaluationReport, ItemEvaluation


class AssertionMetrics(BaseModel):
    total_assertions: int = Field(default=0, ge=0)
    supported_assertions_count: int = Field(default=0, ge=0)
    partially_supported_assertions_count: int = Field(default=0, ge=0)
    unsupported_assertions_count: int = Field(default=0, ge=0)
    contradicted_assertions_count: int = Field(default=0, ge=0)
    # (unsupported + contradicted) / total assertions — the headline rate
    unsupported_assertion_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    # (partially supported + unsupported + contradicted) / total assertions — stricter
    not_fully_supported_assertion_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    # Idea/claim assertions whose [CITED] passages support them ÷ all idea/claim assertions.
    cited_item_assertions: int = Field(default=0, ge=0)
    citation_supported_assertions_count: int = Field(default=0, ge=0)
    assertion_citation_accuracy: float = Field(default=0.0, ge=0.0, le=1.0)


def compute_assertion_metrics(items: Iterable[ItemEvaluation]) -> AssertionMetrics:
    """Count assertion statuses across judged items; items that failed to evaluate are skipped."""
    counts = {"supported": 0, "partially_supported": 0, "unsupported": 0, "contradicted": 0}
    cited_total = cited_ok = 0
    for item in items:
        if item.evaluation_error is not None:
            continue
        for assertion in item.assertions:
            counts[assertion.status] = counts.get(assertion.status, 0) + 1
            if item.item_kind != "summary":
                cited_total += 1
                cited_ok += assertion.citation_supports_assertion
    total = sum(counts.values())
    bad = counts["unsupported"] + counts["contradicted"]
    return AssertionMetrics(
        total_assertions=total,
        supported_assertions_count=counts["supported"],
        partially_supported_assertions_count=counts["partially_supported"],
        unsupported_assertions_count=counts["unsupported"],
        contradicted_assertions_count=counts["contradicted"],
        unsupported_assertion_rate=round(bad / total, 4) if total else 0.0,
        not_fully_supported_assertion_rate=(
            round((bad + counts["partially_supported"]) / total, 4) if total else 0.0
        ),
        cited_item_assertions=cited_total,
        citation_supported_assertions_count=cited_ok,
        assertion_citation_accuracy=round(cited_ok / cited_total, 4) if cited_total else 0.0,
    )


def _collect_eval_files(paths: Iterable[Path]) -> list[Path]:
    files: list[Path] = []
    for path in paths:
        files.extend(sorted(path.rglob("*.eval.json")) if path.is_dir() else [path])
    return files


def main(argv: list[str] | None = None) -> int:
    """CLI: ``tattva-assertion-metrics <eval.json | dir> ...`` — offline, read-only."""
    parser = argparse.ArgumentParser(
        prog="tattva-assertion-metrics",
        description="Recompute assertion-level unsupported rates from saved .eval.json files.",
    )
    parser.add_argument("paths", type=Path, nargs="+", help=".eval.json files or directories")
    parser.add_argument("--out", type=Path, default=None, help="write the table as Markdown")
    parser.add_argument("--json", type=Path, default=None, help="write per-file results as JSON")
    args = parser.parse_args(argv)

    files = _collect_eval_files(args.paths)
    if not files:
        print("No .eval.json files found.", file=sys.stderr)
        return 2

    rows: list[dict] = []
    for f in files:
        try:
            report = EvaluationReport.model_validate_json(f.read_text(encoding="utf-8"))
        except (OSError, ValidationError, ValueError) as exc:
            print(f"skip {f}: {exc}", file=sys.stderr)
            continue
        m = compute_assertion_metrics(report.items)
        rows.append(
            {
                "file": str(f),
                "video_id": report.video_id,
                "pipeline_mode": report.pipeline_mode,
                "judge_model": report.judge_model,
                "item_level_unsupported_claim_rate": report.unsupported_claim_rate,
                **m.model_dump(),
            }
        )

    if not rows:
        print("No readable .eval.json files.", file=sys.stderr)
        return 2

    lines = [
        "| File | Mode | Assertions | Partial / unsupported / contradicted "
        "| Unsupported rate | Not fully supported | Citations per assertion "
        "| Old item-level rate |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(
            f"| `{r['file']}` | {r['pipeline_mode']} | {r['total_assertions']} | "
            f"{r['partially_supported_assertions_count']} / {r['unsupported_assertions_count']} / "
            f"{r['contradicted_assertions_count']} | {r['unsupported_assertion_rate']:.1%} | "
            f"{r['not_fully_supported_assertion_rate']:.1%} | "
            f"{r['assertion_citation_accuracy']:.1%} | "
            f"{r['item_level_unsupported_claim_rate']:.1%} |"
        )
    table = "\n".join(lines) + "\n"
    no_assertions = [r["file"] for r in rows if r["total_assertions"] == 0]
    if no_assertions:
        table += (
            "\nNo assertion-level verdicts (older judge prompt): "
            + ", ".join(f"`{f}`" for f in no_assertions)
            + "\n"
        )
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(table, encoding="utf-8")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(table)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
