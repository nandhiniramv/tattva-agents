"""Judge–human agreement: a blind labelling sheet and Cohen's kappa against the LLM judge.

Every reported number is the judge's opinion, and Pipeline B was revised using that same
judge's feedback. This tool checks the judge against human labels, with no LLM calls:

- ``sample``: draws a stratified, seeded sample of judged items from finished run folders
  and writes ``sheet.csv`` (what the labeller sees) and ``key.json`` (the judge's verdicts,
  arms and sources, kept apart so labelling stays blind). Items identical in both arms are
  listed once (``unchanged``). Items Pipeline B revised appear as ``original`` (Baseline A's
  text) and ``revised`` (B's text): the revised stratum is where the judge grades text
  written from its own suggested fixes.
- ``score``: reads the filled sheet and the key and reports percent agreement and Cohen's
  kappa (4-way verdict, supported vs not, and citation support), by stratum and item kind,
  with a judge × human confusion table.

The judge verdict is rebuilt from the judge's own assertions (``rollup_verdict``), so the
evaluator's automatic downgrade of items already flagged in the note is not counted as the
judge's opinion. ``⚠️ Needs Verification`` text and flags never reach the sheet.

CLI::

    tattva-judge-agreement sample outputs/bench_v1 --n 50 --out-dir outputs/judge_agreement
    tattva-judge-agreement score --sheet outputs/judge_agreement/sheet.csv \
        --key outputs/judge_agreement/key.json
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from tattva.evaluation.evaluator import rollup_verdict
from tattva.evaluation.models import EvaluationReport, GroundingVerdict, ItemEvaluation
from tattva.evaluation.rejudge import DEFAULT_TRANSCRIPT_DIRS, find_transcript, load_run_metadata
from tattva.gateway.models import Transcript, format_timestamp
from tattva.gateway.url import timestamp_url
from tattva.indexing.models import Passage
from tattva.indexing.passages import PassageIndexer

ARMS = ("baseline_a", "verified")
VERDICTS: tuple[GroundingVerdict, ...] = (
    "supported",
    "partially_supported",
    "unsupported",
    "contradicted",
)
_VERDICT_ALIASES = {
    "s": "supported",
    "p": "partially_supported",
    "partial": "partially_supported",
    "u": "unsupported",
    "c": "contradicted",
}
_FLAG_RE = re.compile(r"\s*\[⚠️ Needs Verification:.*\]\s*$", re.DOTALL)
Stratum = Literal["unchanged", "original", "revised"]

SHEET_COLUMNS = [
    "label_id",
    "item_kind",
    "statement",
    "hedged_in_note",
    "cited_passages",
    "other_passages",
    "video_link",
    "human_verdict",
    "human_citation_supports",
    "human_notes",
]

INSTRUCTIONS = """# Judge-agreement labelling instructions

Label each row of `sheet.csv` using only what is said in the video. Open `video_link` to
watch around the cited moment; `cited_passages` are the transcript passages the note cites
and `other_passages` are further passages that may be relevant (both can be incomplete, so
check the video when unsure). Do not look at `key.json` until you have finished.

**human_verdict** (one of; shorthand s / p / u / c is accepted):

- `supported`: every detail (facts, numbers, denominators, speaker, modality) matches.
- `partially_supported`: the topic is there, but a number, qualifier, speaker or modality is
  distorted or missing, or only part of the statement is backed.
- `unsupported`: the statement introduces facts not said in the video.
- `contradicted`: the statement conflicts with what was said.

Also treat dropped hedging ("I think", "roughly", "at the time" stated as certain) as at best
`partially_supported`.

**human_citation_supports** (ideas and claims only; leave blank for summaries): `yes` if the
`cited_passages` themselves directly support every part of the statement, else `no`.

Leave `human_verdict` blank to skip a row; skipped rows are not scored.
"""


class KeyEntry(BaseModel):
    """Hidden ground truth for one sheet row."""

    label_id: str
    video_id: str
    item_id: str
    item_kind: Literal["summary", "idea", "claim"]
    stratum: Stratum
    arms: list[str]
    judge_model: str
    judge_verdict: GroundingVerdict
    judge_citation_supports: bool | None
    source_files: list[str]


class _Candidate(BaseModel):
    video_id: str
    item: ItemEvaluation
    stratum: Stratum
    arms: list[str]
    judge_model: str
    source_files: list[str]
    run_dir: Path
    note_path: Path


def clean_statement(statement: str) -> str:
    """Drop the ``⚠️ Needs Verification`` callout Pipeline B appends to a flagged summary."""
    return _FLAG_RE.sub("", statement).strip()


def judge_verdict(item: ItemEvaluation) -> GroundingVerdict:
    """The judge's verdict from its assertions, ignoring any flag-based downgrade."""
    return rollup_verdict(item.assertions) if item.assertions else item.grounding_verdict


def _judge_citation_supports(item: ItemEvaluation) -> bool | None:
    if item.item_kind == "summary":
        return None
    if item.assertions:
        return all(a.citation_supports_assertion for a in item.assertions)
    return item.citation_supports_statement


def _eval_path(run_dir: Path, vid: str, arm: str, eval_label: str) -> Path | None:
    """``auto`` prefers the full re-score (every item fresh), then the run's own eval."""
    labels = ["full_rescore", ""] if eval_label == "auto" else [eval_label]
    for label in labels:
        name = f"{vid}.{arm}.{label}.eval.json" if label else f"{vid}.{arm}.eval.json"
        path = run_dir / name
        if path.is_file():
            return path
    return None


def collect_candidates(
    paths: Sequence[Path],
    *,
    eval_label: str = "auto",
    include_summary: bool = False,
) -> list[_Candidate]:
    """Judged items from every ``<id>.<arm>.json`` run, with identical statements merged."""
    note_paths: list[Path] = []
    for p in paths:
        found = [p] if p.is_file() else sorted(p.rglob("*.json"))
        note_paths.extend(
            f for f in found if f.name.endswith(tuple(f".{arm}.json" for arm in ARMS))
        )

    # (run_dir, video_id) -> arm -> (eval path, note path)
    runs: dict[tuple[Path, str], dict[str, tuple[Path, Path]]] = defaultdict(dict)
    for note_path in sorted(set(note_paths)):
        arm = next(a for a in ARMS if note_path.name.endswith(f".{a}.json"))
        vid = note_path.name[: -len(f".{arm}.json")]
        ev = _eval_path(note_path.parent, vid, arm, eval_label)
        if ev is not None:
            runs[(note_path.parent, vid)][arm] = (ev, note_path)

    candidates: list[_Candidate] = []
    for (run_dir, vid), by_arm in sorted(runs.items()):
        merged: dict[tuple[str, str], _Candidate] = {}
        for arm in ARMS:
            if arm not in by_arm:
                continue
            ev_path, note_path = by_arm[arm]
            report = EvaluationReport.model_validate_json(ev_path.read_text(encoding="utf-8"))
            for item in report.items:
                if item.evaluation_error is not None:
                    continue
                if item.item_kind == "summary" and not include_summary:
                    continue
                key = (item.item_id, clean_statement(item.statement))
                if key in merged:
                    merged[key].arms.append(arm)
                    merged[key].source_files.append(str(ev_path))
                    continue
                merged[key] = _Candidate(
                    video_id=vid,
                    item=item,
                    stratum="unchanged",
                    arms=[arm],
                    judge_model=report.judge_model,
                    source_files=[str(ev_path)],
                    run_dir=run_dir,
                    note_path=note_path,
                )
        both_arms = len(by_arm) == len(ARMS)
        for cand in merged.values():
            # With both arms present, text in only one arm was changed by the reviser.
            if both_arms and cand.arms == ["verified"]:
                cand.stratum = "revised"
            elif both_arms and cand.arms == ["baseline_a"]:
                cand.stratum = "original"
        candidates.extend(merged.values())
    return candidates


def stratified_sample(
    candidates: Sequence[_Candidate], n: int, *, seed: int = 0
) -> list[_Candidate]:
    """Spread ``n`` picks evenly over (stratum, judge says supported?) cells, then fill."""
    rng = random.Random(seed)
    cells: dict[tuple[str, bool], list[_Candidate]] = defaultdict(list)
    for cand in candidates:
        cells[(cand.stratum, judge_verdict(cand.item) == "supported")].append(cand)
    for members in cells.values():
        rng.shuffle(members)

    picked: list[_Candidate] = []
    keys = sorted(cells)
    while len(picked) < min(n, len(candidates)):
        progressed = False
        for key in keys:
            if cells[key] and len(picked) < n:
                picked.append(cells[key].pop())
                progressed = True
        if not progressed:
            break
    rng.shuffle(picked)
    return picked


def _passage_block(passages: Iterable[Passage]) -> str:
    return "\n\n".join(
        f"[{format_timestamp(p.start_seconds)}-{format_timestamp(p.end_seconds)}] {p.text}"
        for p in passages
    )


def _load_passages(
    cand: _Candidate,
    transcript_dirs: Sequence[Path],
    max_words: int | None,
    overlap_words: int | None,
    cache: dict[tuple[Path, str], dict[str, Passage]],
) -> dict[str, Passage]:
    key = (cand.run_dir, cand.video_id)
    if key in cache:
        return cache[key]
    t_path = find_transcript(cand.video_id, cand.note_path, transcript_dirs)
    if t_path is None:
        raise FileNotFoundError(
            f"transcript for {cand.video_id} not found (use --transcripts-dir)"
        )
    transcript = Transcript.model_validate_json(t_path.read_text(encoding="utf-8"))
    chunking = load_run_metadata(cand.note_path, cand.video_id).get("chunking") or {}
    indexer = PassageIndexer(
        max_words=max_words or chunking.get("max_words", 120),
        overlap_words=overlap_words
        if overlap_words is not None
        else chunking.get("overlap_words", 20),
    )
    cache[key] = {p.id: p for p in indexer.build(transcript)}
    return cache[key]


def build_sheet(
    sample: Sequence[_Candidate],
    *,
    transcript_dirs: Sequence[Path],
    max_words: int | None = None,
    overlap_words: int | None = None,
) -> tuple[list[dict[str, str]], list[KeyEntry]]:
    """Sheet rows (no verdicts, arms or flags) and the matching hidden key."""
    cache: dict[tuple[Path, str], dict[str, Passage]] = {}
    rows: list[dict[str, str]] = []
    key: list[KeyEntry] = []
    for idx, cand in enumerate(sample, start=1):
        label_id = f"L{idx:03d}"
        item = cand.item
        by_id = _load_passages(cand, transcript_dirs, max_words, overlap_words, cache)
        cited_ids = list(dict.fromkeys(c.passage_id for c in item.citation_checks))
        other_ids = [
            pid
            for pid in dict.fromkeys(
                [*item.best_supporting_passage_ids]
                + [pid for a in item.assertions for pid in a.supporting_passage_ids]
            )
            if pid not in cited_ids
        ]
        cited = [by_id[pid] for pid in cited_ids if pid in by_id]
        others = sorted((by_id[pid] for pid in other_ids if pid in by_id),
                        key=lambda p: p.start_seconds)
        anchor = cited[0].start_seconds if cited else (others[0].start_seconds if others else 0)
        rows.append(
            {
                "label_id": label_id,
                "item_kind": item.item_kind,
                "statement": clean_statement(item.statement),
                "hedged_in_note": "yes" if item.speaker_hedging else "no",
                "cited_passages": _passage_block(cited),
                "other_passages": _passage_block(others),
                "video_link": timestamp_url(cand.video_id, anchor),
                "human_verdict": "",
                "human_citation_supports": "",
                "human_notes": "",
            }
        )
        key.append(
            KeyEntry(
                label_id=label_id,
                video_id=cand.video_id,
                item_id=item.item_id,
                item_kind=item.item_kind,
                stratum=cand.stratum,
                arms=cand.arms,
                judge_model=cand.judge_model,
                judge_verdict=judge_verdict(item),
                judge_citation_supports=_judge_citation_supports(item),
                source_files=cand.source_files,
            )
        )
    return rows, key


# ---- scoring -----------------------------------------------------------------------


class AgreementStat(BaseModel):
    n: int = 0
    agreement: float | None = None
    kappa: float | None = None


class AgreementReport(BaseModel):
    judge_models: list[str]
    labelled: int
    skipped: int
    verdict: AgreementStat
    supported_vs_not: AgreementStat
    citation: AgreementStat
    by_stratum: dict[str, AgreementStat] = Field(default_factory=dict)
    by_kind: dict[str, AgreementStat] = Field(default_factory=dict)
    # Share of items called supported, by stratum: positive gap = judge more lenient.
    supported_rate_judge: dict[str, float] = Field(default_factory=dict)
    supported_rate_human: dict[str, float] = Field(default_factory=dict)
    confusion: dict[str, dict[str, int]] = Field(default_factory=dict)


def cohen_kappa(pairs: Sequence[tuple[str, str]]) -> AgreementStat:
    """Percent agreement and Cohen's kappa; kappa is ``None`` when chance agreement is 1."""
    n = len(pairs)
    if n == 0:
        return AgreementStat()
    observed = sum(a == b for a, b in pairs) / n
    left = Counter(a for a, _ in pairs)
    right = Counter(b for _, b in pairs)
    expected = sum(left[c] * right[c] for c in set(left) | set(right)) / (n * n)
    kappa = None if expected >= 1.0 else round((observed - expected) / (1 - expected), 4)
    return AgreementStat(n=n, agreement=round(observed, 4), kappa=kappa)


def parse_verdict(raw: str) -> GroundingVerdict | None:
    value = raw.strip().lower().replace(" ", "_").replace("-", "_")
    if not value:
        return None
    value = _VERDICT_ALIASES.get(value, value)
    if value not in VERDICTS:
        raise ValueError(f"unknown human_verdict {raw!r}; use one of {', '.join(VERDICTS)}")
    return value  # type: ignore[return-value]


def parse_yes_no(raw: str) -> bool | None:
    value = raw.strip().lower()
    if not value:
        return None
    if value in {"y", "yes", "true", "1"}:
        return True
    if value in {"n", "no", "false", "0"}:
        return False
    raise ValueError(f"human_citation_supports must be yes/no, got {raw!r}")


def score_agreement(
    sheet_rows: Sequence[dict[str, str]], key: Sequence[KeyEntry]
) -> AgreementReport:
    by_label = {k.label_id: k for k in key}
    labelled: list[tuple[KeyEntry, GroundingVerdict, bool | None]] = []
    skipped = 0
    for row in sheet_rows:
        entry = by_label.get(row.get("label_id", "").strip())
        if entry is None:
            raise ValueError(f"sheet row {row.get('label_id')!r} is not in the key")
        try:
            human = parse_verdict(row.get("human_verdict", ""))
            human_cite = parse_yes_no(row.get("human_citation_supports", ""))
        except ValueError as exc:
            raise ValueError(f"{entry.label_id}: {exc}") from exc
        if human is None:
            skipped += 1
            continue
        labelled.append((entry, human, human_cite))

    def stat(rows: Iterable[tuple[KeyEntry, GroundingVerdict, bool | None]]) -> AgreementStat:
        return cohen_kappa([(e.judge_verdict, h) for e, h, _ in rows])

    def supported_rate(values: Sequence[str]) -> float:
        return round(sum(v == "supported" for v in values) / len(values), 4) if values else 0.0

    confusion = {j: {h: 0 for h in VERDICTS} for j in VERDICTS}
    for e, h, _ in labelled:
        confusion[e.judge_verdict][h] += 1

    strata = sorted({e.stratum for e, _, _ in labelled})
    kinds = sorted({e.item_kind for e, _, _ in labelled})
    return AgreementReport(
        judge_models=sorted({e.judge_model for e, _, _ in labelled}),
        labelled=len(labelled),
        skipped=skipped,
        verdict=stat(labelled),
        supported_vs_not=cohen_kappa(
            [(str(e.judge_verdict == "supported"), str(h == "supported")) for e, h, _ in labelled]
        ),
        citation=cohen_kappa(
            [
                (str(e.judge_citation_supports), str(hc))
                for e, _, hc in labelled
                if e.judge_citation_supports is not None and hc is not None
            ]
        ),
        by_stratum={s: stat(r for r in labelled if r[0].stratum == s) for s in strata},
        by_kind={k: stat(r for r in labelled if r[0].item_kind == k) for k in kinds},
        supported_rate_judge={
            s: supported_rate([e.judge_verdict for e, _, _ in labelled if e.stratum == s])
            for s in strata
        },
        supported_rate_human={
            s: supported_rate([h for e, h, _ in labelled if e.stratum == s]) for s in strata
        },
        confusion=confusion,
    )


def _fmt(stat: AgreementStat) -> str:
    if stat.n == 0:
        return "n=0 | – | –"
    kappa = "n/a" if stat.kappa is None else f"{stat.kappa:.2f}"
    return f"n={stat.n} | {stat.agreement:.1%} | {kappa}"


def render_markdown(report: AgreementReport) -> str:
    lines = [
        "# Judge–human agreement",
        "",
        f"Judge: {', '.join(f'`{m}`' for m in report.judge_models) or '–'}. "
        f"Labelled {report.labelled} item(s), skipped {report.skipped}.",
        "",
        "| Measure | Items | Agreement | Cohen's kappa |",
        "|---|---:|---:|---:|",
        f"| Verdict (4-way) | {_fmt(report.verdict)} |",
        f"| Supported vs not | {_fmt(report.supported_vs_not)} |",
        f"| Citation supports statement | {_fmt(report.citation)} |",
    ]
    lines += [f"| Verdict, {s} items | {_fmt(st)} |" for s, st in report.by_stratum.items()]
    lines += [f"| Verdict, {k} | {_fmt(st)} |" for k, st in report.by_kind.items()]
    lines += [
        "",
        "*Unchanged* items are identical in both arms; *original* is Baseline A's text of items "
        "Pipeline B revised; *revised* is B's text, written from the judge's own suggested fixes.",
        "",
        "| Stratum | Judge: supported | Human: supported | Gap |",
        "|---|---:|---:|---:|",
    ]
    for s, judge_rate in report.supported_rate_judge.items():
        human_rate = report.supported_rate_human.get(s, 0.0)
        lines.append(
            f"| {s} | {judge_rate:.1%} | {human_rate:.1%} | {judge_rate - human_rate:+.1%} |"
        )
    lines += ["", "Confusion (rows: judge, columns: human):", ""]
    lines.append("| judge \\ human | " + " | ".join(VERDICTS) + " |")
    lines.append("|---|" + "---:|" * len(VERDICTS))
    for j in VERDICTS:
        lines.append(f"| {j} | " + " | ".join(str(report.confusion[j][h]) for h in VERDICTS) + " |")
    return "\n".join(lines) + "\n"


# ---- CLI ---------------------------------------------------------------------------


def _cmd_sample(args: argparse.Namespace) -> int:
    candidates = collect_candidates(
        args.paths, eval_label=args.eval_label, include_summary=args.include_summary
    )
    if not candidates:
        print("No judged items found (need <id>.<arm>.json with a matching eval file).",
              file=sys.stderr)
        return 2
    sample = stratified_sample(candidates, args.n, seed=args.seed)
    try:
        rows, key = build_sheet(
            sample,
            transcript_dirs=args.transcripts_dir or list(DEFAULT_TRANSCRIPT_DIRS),
            max_words=args.max_words,
            overlap_words=args.overlap_words,
        )
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    out: Path = args.out_dir
    sheet_path, key_path = out / "sheet.csv", out / "key.json"
    if not args.overwrite and (sheet_path.exists() or key_path.exists()):
        print(f"error: {out} already has a sheet; pass --overwrite or another --out-dir",
              file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    with sheet_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=SHEET_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    key_path.write_text(
        json.dumps([k.model_dump() for k in key], indent=2), encoding="utf-8"
    )
    (out / "INSTRUCTIONS.md").write_text(INSTRUCTIONS, encoding="utf-8")
    cells = Counter((c.stratum, judge_verdict(c.item) == "supported") for c in sample)
    print(
        f"Sampled {len(sample)} of {len(candidates)} item(s): "
        + ", ".join(
            f"{s}/{'supported' if ok else 'not supported'}={n}"
            for (s, ok), n in sorted(cells.items())
        ),
        file=sys.stderr,
    )
    print(f"wrote {sheet_path}, {key_path} and INSTRUCTIONS.md", file=sys.stderr)
    return 0


def _cmd_score(args: argparse.Namespace) -> int:
    with args.sheet.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    key = [KeyEntry.model_validate(k) for k in json.loads(args.key.read_text(encoding="utf-8"))]
    try:
        report = score_agreement(rows, key)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    md = render_markdown(report)
    out = args.out or args.sheet.with_name("agreement.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    out.with_suffix(".json").write_text(report.model_dump_json(indent=2), encoding="utf-8")
    print(md)
    print(f"wrote {out}", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tattva-judge-agreement",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    s = sub.add_parser("sample", help="write a blind labelling sheet and its hidden key")
    s.add_argument("paths", nargs="+", type=Path, help="run folders or note JSON files")
    s.add_argument("--n", type=int, default=50)
    s.add_argument("--seed", type=int, default=0)
    s.add_argument(
        "--eval-label",
        default="auto",
        help="auto (full re-score if present, else the run's eval), '' for the run's eval, "
        "or a label such as full_rescore / rejudge_<model>",
    )
    s.add_argument("--include-summary", action="store_true",
                   help="also sample summaries (long; judged against many passages)")
    s.add_argument("--transcripts-dir", type=Path, action="append", default=None)
    s.add_argument("--max-words", type=int, default=None, help="default: the run's chunking")
    s.add_argument("--overlap-words", type=int, default=None)
    s.add_argument("--out-dir", type=Path, default=Path("outputs/judge_agreement"))
    s.add_argument("--overwrite", action="store_true")

    sc = sub.add_parser("score", help="score a filled sheet against the key")
    sc.add_argument("--sheet", type=Path, required=True)
    sc.add_argument("--key", type=Path, required=True)
    sc.add_argument("--out", type=Path, default=None, help="default: agreement.md beside sheet")

    args = parser.parse_args(argv)
    if args.command == "sample":
        if args.n < 1:
            parser.error("--n must be at least 1")
        return _cmd_sample(args)
    return _cmd_score(args)


if __name__ == "__main__":
    raise SystemExit(main())
