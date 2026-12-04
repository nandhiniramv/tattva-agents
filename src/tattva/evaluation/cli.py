"""CLI: ``tattva-eval <draft.json>`` (Component 4 retrieval + Component 5 evaluation)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pydantic import ValidationError

from tattva.evaluation.evaluator import NotesEvaluator
from tattva.evaluation.ragas_eval import compute_ragas_faithfulness
from tattva.evaluation.retriever import EvidenceRetriever
from tattva.gateway.models import Transcript
from tattva.indexing.chroma import ChromaPassageStore
from tattva.llm.client import LiteLLMClient, LLMError
from tattva.notes.models import StructuredNote


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tattva-eval", description=__doc__)
    parser.add_argument("note", type=Path, help="StructuredNote JSON file (e.g. *.draft.json)")
    parser.add_argument("--chroma-dir", type=Path, default=Path("data/chroma"))
    parser.add_argument("--collection", default="tattva_passages")
    parser.add_argument(
        "--transcript",
        type=Path,
        default=None,
        help="optional cached Transcript JSON (used for exact video_duration_seconds)",
    )
    parser.add_argument("--judge-model", default=None, help="LiteLLM judge model override")
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--max-workers", type=int, default=3, help="concurrent judge workers")
    parser.add_argument(
        "--ragas",
        action="store_true",
        help="also compute Ragas Faithfulness (requires `pip install -e '.[eval]'`)",
    )
    parser.add_argument("--format", choices=["summary", "json"], default="summary")
    parser.add_argument("--out", type=Path, default=None, help="write report to file")
    args = parser.parse_args(argv)

    try:
        note = StructuredNote.model_validate_json(args.note.read_text(encoding="utf-8"))
        video_duration: float | None = None
        if args.transcript is not None:
            transcript = Transcript.model_validate_json(
                args.transcript.read_text(encoding="utf-8")
            )
            video_duration = transcript.duration_seconds
    except (OSError, ValidationError, ValueError) as exc:
        print(f"Unable to load note or transcript JSON: {exc}", file=sys.stderr)
        return 2

    try:
        with ChromaPassageStore(args.chroma_dir, collection_name=args.collection) as store:
            video_passages = store.get_video_passages(note.video_id)
            bundle = EvidenceRetriever(store, top_k=args.top_k).retrieve_for_note(note)
    except ValueError as exc:
        print(f"Evidence retrieval failed: {exc}", file=sys.stderr)
        return 2

    try:
        judge_client = (
            LiteLLMClient(model=args.judge_model)
            if args.judge_model
            else LiteLLMClient.from_env(role="judge")
        )
    except ValueError as exc:
        print(f"Model configuration error: {exc}", file=sys.stderr)
        return 2
    ragas_fn = compute_ragas_faithfulness if args.ragas else None
    evaluator = NotesEvaluator(judge_client, ragas_scorer=ragas_fn, max_workers=args.max_workers)

    try:
        report = evaluator.evaluate(
            note,
            bundle,
            video_passages=video_passages,
            video_duration_seconds=video_duration,
        )
    except (LLMError, RuntimeError, ValueError) as exc:
        print(f"Evaluation failed: {exc}", file=sys.stderr)
        return 3

    if report.evaluation_incomplete and report.scored_items_count == 0:
        print("Evaluation failed: all items failed to score.", file=sys.stderr)
        return 3

    if args.format == "json":
        output = report.model_dump_json(indent=2)
    else:
        gate = "PASS" if report.passed_gate else "FAIL"
        lines = [
            f"# Evaluation Report: {note.title or note.video_id}",
            (
                f"Video: {report.video_id} | Mode: {report.pipeline_mode} | "
                f"Judge: {report.judge_model} | Gate: {gate}"
            ),
            "",
            f"- Groundedness          : {report.groundedness:.1%} "
            f"({report.supported_count}/{report.total_items})",
            f"- Attribution accuracy  : {report.attribution_accuracy:.1%} "
            f"({report.valid_citations_count}/{report.total_citations})",
            f"- Unsupported-claim rate: {report.unsupported_claim_rate:.1%} "
            f"({report.unsupported_claims_count}/{report.total_claims})",
        ]
        if report.ragas_faithfulness is not None:
            lines.append(f"- Ragas faithfulness    : {report.ragas_faithfulness:.4f}")
        if report.failing_item_ids:
            lines.append(f"- Items needing revision: {', '.join(report.failing_item_ids)}")
        lines.append("")
        lines.append("## Per-Item Verdicts")
        for it in report.items:
            status = "OK" if not it.needs_revision else "NEEDS_REVISION"
            lines.append(
                f"- [{status}] {it.item_id} ({it.item_kind}): "
                f"verdict={it.grounding_verdict}, "
                f"det_cite={it.deterministic_citations_valid}, "
                f"cite_supports={it.citation_supports_statement}, "
                f"hedging_ok={it.hedging_preserved}"
            )
            lines.append(f"  Rationale: {it.rationale}")
            if it.suggested_fix:
                lines.append(f"  Suggested fix: {it.suggested_fix}")
        output = "\n".join(lines)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(output, encoding="utf-8")
        print(
            f"wrote {args.out} (gate={'PASS' if report.passed_gate else 'FAIL'}, "
            f"groundedness={report.groundedness:.1%}, "
            f"attribution={report.attribution_accuracy:.1%}, "
            f"unsupported_claims={report.unsupported_claim_rate:.1%})"
        )
    else:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
