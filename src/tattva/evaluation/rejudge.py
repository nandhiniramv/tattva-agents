"""Re-judge every item of saved notes: full re-score and second-judge checks.

Pipeline B's carry-forward evaluation re-judges only revised items. This CLI re-judges
*every* item of a saved note from a finished run folder, with no note generation:

- **Full re-score** (default judge): ``<id>.verified.full_rescore.eval.json``.
- **Second judge** (``--judge-model`` other than the run's judge):
  ``<id>.<arm>.rejudge_<model>.eval.json``. Run it on both arms to see whether the A → B
  gain holds under an independent judge.

Retrieval settings (``top_k``, chunking) default to the run's ``run_metadata.json`` so the
re-score is comparable with the original. Original files are never modified.

CLI: ``tattva-rejudge outputs/bench_v1 [--arms verified baseline_a] [--judge-model ...]``
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from tattva.evaluation.assertion_metrics import compute_assertion_metrics
from tattva.evaluation.evaluator import NotesEvaluator
from tattva.evaluation.models import EvaluationReport
from tattva.evaluation.retriever import EvidenceRetriever
from tattva.gateway.models import Transcript
from tattva.indexing.chroma import ChromaPassageStore
from tattva.indexing.passages import PassageIndexer
from tattva.llm.client import LiteLLMClient, LLMClient, is_fatal_llm_error
from tattva.notes.models import StructuredNote

ARMS = ("verified", "baseline_a")
DEFAULT_TRANSCRIPT_DIRS = (Path("data/benchmarks/transcripts"),)


class RejudgeRow(BaseModel):
    """Original vs re-judged scores for one note."""

    video_id: str
    arm: str
    label: str
    original_judge: str
    rejudge_judge: str
    items: int
    original_groundedness: float
    rejudge_groundedness: float
    original_attribution: float
    rejudge_attribution: float
    original_unsupported_assertions: float
    rejudge_unsupported_assertions: float
    # Partial-credit citations (idea/claim assertions backed by their own cited passages).
    original_assertion_citations: float = 0.0
    rejudge_assertion_citations: float = 0.0
    verdict_agreement: float
    needs_revision_agreement: float
    rejudge_incomplete: bool
    out_file: str


def slug(model: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", model.split("/")[-1]).strip("-").lower()


def output_label(judge_model: str, original_judge: str | None) -> str:
    """``full_rescore`` for the run's own judge, ``rejudge_<model>`` for any other."""
    if original_judge is None or judge_model == original_judge:
        return "full_rescore"
    return f"rejudge_{slug(judge_model)}"


_FLAG_NOTE_RE = re.compile(r"\s*\[⚠️ Needs Verification:.*\]\s*$", re.DOTALL)


def strip_pipeline_flags(note: StructuredNote) -> StructuredNote:
    """Remove Pipeline B's ``⚠️ Needs Verification`` flags before re-judging.

    The flags are the pipeline's own output, not part of what the speaker said. Left in,
    the evaluator forces every flagged item to at best ``partially_supported`` and the judge
    reads the flag note as part of the summary, which biases the full re-score against B.
    """
    return note.model_copy(
        update={
            "summary": _FLAG_NOTE_RE.sub("", note.summary),
            "key_ideas": [
                i.model_copy(update={"flagged": False, "flag_reason": None})
                for i in note.key_ideas
            ],
            "claims": [
                c.model_copy(update={"flagged": False, "flag_reason": None})
                for c in note.claims
            ],
        }
    )


def find_note_files(paths: Sequence[Path], arms: Sequence[str]) -> list[Path]:
    """``<id>.<arm>.json`` notes under the given files or directories (recursive)."""
    suffixes = tuple(f".{arm}.json" for arm in arms)
    found: list[Path] = []
    for p in paths:
        candidates = [p] if p.is_file() else sorted(p.rglob("*.json"))
        found.extend(c for c in candidates if c.name.endswith(suffixes))
    return sorted(dict.fromkeys(found))


def _transcript_video_id(path: Path) -> str | None:
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("video_id")
    except (OSError, ValueError, AttributeError):
        return None


def find_transcript(
    video_id: str, note_path: Path, transcript_dirs: Sequence[Path]
) -> Path | None:
    """Look in ``--transcripts-dir`` first, then above the run.

    A generically named ``transcript.json`` is used only if it is this video's transcript, so
    several ``--transcripts-dir`` folders (one per pilot) can be given at once.
    """
    places = [(d, ("transcript.json",)) for d in transcript_dirs]
    places += [(p, ("transcript.json",)) for p in list(note_path.parents)[:4]]
    for d, generic in places:
        for name in (f"{video_id}.json", f"{video_id}.transcript.json", *generic):
            cand = d / name
            if cand.is_file() and (
                name.startswith(video_id) or _transcript_video_id(cand) == video_id
            ):
                return cand
    return None


def load_run_metadata(note_path: Path, video_id: str) -> dict[str, Any]:
    meta = note_path.parent / f"{video_id}.run_metadata.json"
    if not meta.is_file():
        return {}
    try:
        return json.loads(meta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _agreement(a: EvaluationReport, b: EvaluationReport) -> tuple[float, float]:
    """Share of items (scored in both) with the same verdict / same needs_revision."""
    orig = {it.item_id: it for it in a.items if it.evaluation_error is None}
    pairs = [
        (orig[it.item_id], it)
        for it in b.items
        if it.evaluation_error is None and it.item_id in orig
    ]
    if not pairs:
        return 0.0, 0.0
    verdict = sum(x.grounding_verdict == y.grounding_verdict for x, y in pairs) / len(pairs)
    revise = sum(x.needs_revision == y.needs_revision for x, y in pairs) / len(pairs)
    return round(verdict, 4), round(revise, 4)


def rejudge_note(
    note_path: Path,
    *,
    judge_client: LLMClient,
    store: ChromaPassageStore,
    transcript_dirs: Sequence[Path],
    top_k: int | None,
    max_words: int | None,
    overlap_words: int | None,
    max_workers: int,
    skip_existing: bool,
) -> RejudgeRow | str:
    """Re-judge one saved note. Returns a row, or a skip/error message."""
    note = strip_pipeline_flags(
        StructuredNote.model_validate_json(note_path.read_text(encoding="utf-8"))
    )
    vid = note.video_id
    arm = note_path.name[len(vid) + 1 : -len(".json")]
    original_path = note_path.with_name(f"{vid}.{arm}.eval.json")
    original = (
        EvaluationReport.model_validate_json(original_path.read_text(encoding="utf-8"))
        if original_path.is_file()
        else None
    )
    label = output_label(judge_client.model, original.judge_model if original else None)
    out_path = note_path.with_name(f"{vid}.{arm}.{label}.eval.json")
    rejudged: EvaluationReport | None = None
    if skip_existing and out_path.is_file():
        saved = EvaluationReport.model_validate_json(out_path.read_text(encoding="utf-8"))
        if not saved.evaluation_incomplete:  # re-run notes with unscored items
            rejudged = saved
    if rejudged is None:
        t_path = find_transcript(vid, note_path, transcript_dirs)
        if t_path is None:
            return f"{note_path}: transcript for {vid} not found (use --transcripts-dir)"
        transcript = Transcript.model_validate_json(t_path.read_text(encoding="utf-8"))
        if transcript.content_sha256 != note.transcript_sha256:
            return f"{note_path}: transcript {t_path} has a different SHA than the note"

        meta = load_run_metadata(note_path, vid)
        chunking = meta.get("chunking") or {}
        indexer = PassageIndexer(
            max_words=max_words or chunking.get("max_words", 120),
            overlap_words=overlap_words
            if overlap_words is not None
            else chunking.get("overlap_words", 20),
        )
        passages, _ = indexer.load_or_index(transcript, store)
        k = top_k or (meta.get("judge_settings") or {}).get("top_k") or 5
        bundle = EvidenceRetriever(store, top_k=k).retrieve_for_note(note)
        evaluator = NotesEvaluator(judge_client, max_workers=max_workers)
        rejudged = evaluator.evaluate(
            note,
            bundle,
            video_passages=passages,
            video_duration_seconds=transcript.duration_seconds,
        )
        out_path.write_text(rejudged.model_dump_json(indent=2), encoding="utf-8")

    base = original or rejudged
    verdict_agree, revise_agree = _agreement(base, rejudged) if original else (1.0, 1.0)
    # Recomputed from items: older eval files predate the assertion-level fields.
    base_am = compute_assertion_metrics(base.items)
    re_am = compute_assertion_metrics(rejudged.items)
    return RejudgeRow(
        video_id=vid,
        arm=arm,
        label=label,
        original_judge=base.judge_model,
        rejudge_judge=rejudged.judge_model,
        items=rejudged.total_items,
        original_groundedness=base.groundedness,
        rejudge_groundedness=rejudged.groundedness,
        original_attribution=base.attribution_accuracy,
        rejudge_attribution=rejudged.attribution_accuracy,
        # Recomputed from items: older eval files predate the assertion-rate fields.
        original_unsupported_assertions=base_am.unsupported_assertion_rate,
        rejudge_unsupported_assertions=re_am.unsupported_assertion_rate,
        original_assertion_citations=base_am.assertion_citation_accuracy,
        rejudge_assertion_citations=re_am.assertion_citation_accuracy,
        verdict_agreement=verdict_agree,
        needs_revision_agreement=revise_agree,
        rejudge_incomplete=rejudged.evaluation_incomplete,
        out_file=str(out_path),
    )


def render_markdown(rows: Sequence[RejudgeRow], judge_model: str) -> str:
    lines = [
        "# Re-judge summary",
        "",
        f"Re-judge model: `{judge_model}`. Every item re-judged; originals unchanged.",
        "*Original* is the run's saved evaluation (carry-forward for Pipeline B).",
        "",
        "| Video | Arm | Items | Groundedness orig → re | Citations orig → re "
        "| Citations per assertion orig → re "
        "| Unsupported assertions orig → re | Verdict agreement | Needs-revision agreement |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        flag = " ⚠️ incomplete" if r.rejudge_incomplete else ""
        lines.append(
            f"| `{r.video_id}`{flag} | {r.arm} | {r.items} "
            f"| {r.original_groundedness:.1%} → {r.rejudge_groundedness:.1%} "
            f"| {r.original_attribution:.1%} → {r.rejudge_attribution:.1%} "
            f"| {r.original_assertion_citations:.1%} → {r.rejudge_assertion_citations:.1%} "
            f"| {r.original_unsupported_assertions:.1%} → {r.rejudge_unsupported_assertions:.1%} "
            f"| {r.verdict_agreement:.1%} | {r.needs_revision_agreement:.1%} |"
        )
    for arm in sorted({r.arm for r in rows}):
        sub = [r for r in rows if r.arm == arm]
        n = len(sub)

        def mean(attr: str, sub: list[RejudgeRow] = sub, n: int = n) -> float:
            return sum(getattr(r, attr) for r in sub) / n

        lines.append(
            f"| **mean** | {arm} | {sum(r.items for r in sub)} "
            f"| {mean('original_groundedness'):.1%} → {mean('rejudge_groundedness'):.1%} "
            f"| {mean('original_attribution'):.1%} → {mean('rejudge_attribution'):.1%} "
            f"| {mean('original_assertion_citations'):.1%} → "
            f"{mean('rejudge_assertion_citations'):.1%} "
            f"| {mean('original_unsupported_assertions'):.1%} → "
            f"{mean('rejudge_unsupported_assertions'):.1%} "
            f"| {mean('verdict_agreement'):.1%} | {mean('needs_revision_agreement'):.1%} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tattva-rejudge", description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path, help="run folders or note JSON files")
    parser.add_argument("--arms", nargs="+", choices=ARMS, default=["verified"])
    parser.add_argument("--judge-model", default=None, help="default: TATTVA_JUDGE_MODEL")
    parser.add_argument(
        "--transcripts-dir",
        type=Path,
        action="append",
        default=None,
        help="repeatable; default data/benchmarks/transcripts, then transcript.json above the run",
    )
    parser.add_argument("--top-k", type=int, default=None, help="default: the run's top_k")
    parser.add_argument("--max-words", type=int, default=None, help="default: the run's chunking")
    parser.add_argument("--overlap-words", type=int, default=None)
    parser.add_argument("--judge-workers", type=int, default=3)
    parser.add_argument("--chroma-dir", type=Path, default=Path("outputs/rejudge/chroma"))
    parser.add_argument("--out", type=Path, default=None, help="summary Markdown path")
    parser.add_argument("--skip-existing", action="store_true")
    args = parser.parse_args(argv)

    notes = find_note_files(args.paths, args.arms)
    if not notes:
        print(f"No <id>.{{{','.join(args.arms)}}}.json notes found.", file=sys.stderr)
        return 2
    try:
        judge_client = LiteLLMClient.from_env(role="judge", model=args.judge_model)
    except ValueError as exc:
        print(f"Model configuration error: {exc}", file=sys.stderr)
        return 2
    print(
        f"Re-judging {len(notes)} note(s) with {judge_client.model} "
        f"(effort {getattr(judge_client, 'reasoning_effort', None) or 'model default'})",
        file=sys.stderr,
    )

    rows: list[RejudgeRow] = []
    failures: list[str] = []
    transcript_dirs = args.transcripts_dir or list(DEFAULT_TRANSCRIPT_DIRS)
    with ChromaPassageStore(args.chroma_dir) as store:
        for note_path in notes:
            try:
                result = rejudge_note(
                    note_path,
                    judge_client=judge_client,
                    store=store,
                    transcript_dirs=transcript_dirs,
                    top_k=args.top_k,
                    max_words=args.max_words,
                    overlap_words=args.overlap_words,
                    max_workers=args.judge_workers,
                    skip_existing=args.skip_existing,
                )
            except Exception as exc:  # noqa: BLE001 - keep going, report at the end
                result = f"{note_path}: {type(exc).__name__}: {exc}"
                if is_fatal_llm_error(exc):
                    failures.append(result)
                    print(
                        f"FAILED {result}\nStopping: account-level error (credit, API key or "
                        "permission). Fix it, then rerun with --skip-existing to resume.",
                        file=sys.stderr,
                    )
                    break
            if isinstance(result, str):
                failures.append(result)
                print(f"FAILED {result}", file=sys.stderr)
            else:
                rows.append(result)
                print(
                    f"{result.video_id}.{result.arm}: groundedness "
                    f"{result.original_groundedness:.1%} → {result.rejudge_groundedness:.1%}",
                    file=sys.stderr,
                )

    if rows:
        md = render_markdown(rows, judge_client.model)
        first = args.paths[0]
        out = args.out or (first if first.is_dir() else first.parent) / (
            f"rejudge_{rows[0].label}_summary.md"
        )
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8")
        out.with_suffix(".json").write_text(
            json.dumps([r.model_dump() for r in rows], indent=2), encoding="utf-8"
        )
        print(md)
        print(f"wrote {out}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
