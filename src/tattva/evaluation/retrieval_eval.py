"""Retrieval recall@k against human-annotated timestamps (no LLM calls).

Each gold key idea / claim in ``data/benchmarks/annotations/<id>.json`` has text and a
``[start_seconds, end_seconds]`` span. We query the passage store with the gold text and
count a hit when a returned passage's time range overlaps the gold span. This isolates
retrieval quality from generation and judging.

CLI: ``tattva-retrieval-eval --out-dir outputs/retrieval_eval``
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from tattva.evaluation.coverage import VideoAnnotation
from tattva.gateway.models import Transcript
from tattva.indexing.chroma import ChromaPassageStore
from tattva.indexing.models import Passage, PassageMatch
from tattva.indexing.passages import PassageIndexer

ItemKind = Literal["key_idea", "claim"]
DEFAULT_KS = (1, 3, 5, 10)


class GoldQuery(BaseModel):
    video_id: str
    gold_id: str
    kind: ItemKind
    text: str
    start_seconds: float
    end_seconds: float


class QueryResult(BaseModel):
    """First rank (1-based) at which a retrieved passage overlaps the gold span."""

    video_id: str
    gold_id: str
    kind: ItemKind
    rank: int | None = None
    rank_with_cutoff: int | None = None
    best_distance: float | None = None


class RecallSummary(BaseModel):
    kind: str
    cutoff: str
    n: int
    recall_at_k: dict[int, float] = Field(default_factory=dict)
    mrr: float


def spans_overlap(passage: Passage, query: GoldQuery) -> bool:
    return passage.start_seconds < query.end_seconds and query.start_seconds < passage.end_seconds


def gold_queries(annotation: VideoAnnotation) -> list[GoldQuery]:
    """Filled key ideas and claims that have both text and a valid time span."""
    out: list[GoldQuery] = []
    groups: Sequence[tuple[ItemKind, list, str]] = (
        ("key_idea", annotation.key_ideas, "idea"),
        ("claim", annotation.claims, "claim"),
    )
    for kind, items, field in groups:
        for item in items:
            text = (getattr(item, field) or "").strip()
            if not text or item.start_seconds is None or item.end_seconds is None:
                continue
            if item.end_seconds <= item.start_seconds:
                continue
            out.append(
                GoldQuery(
                    video_id=annotation.video_id,
                    gold_id=item.id,
                    kind=kind,
                    text=text,
                    start_seconds=item.start_seconds,
                    end_seconds=item.end_seconds,
                )
            )
    return out


def first_hit_rank(matches: Sequence[PassageMatch], query: GoldQuery) -> int | None:
    return next(
        (i for i, m in enumerate(matches, start=1) if spans_overlap(m.passage, query)),
        None,
    )


def evaluate_query(
    store: ChromaPassageStore,
    query: GoldQuery,
    *,
    max_k: int,
    max_distance: float | None,
) -> QueryResult:
    matches = store.search(query.text, top_k=max_k, video_id=query.video_id)
    # Mirror EvidenceRetriever: the distance cut-off is applied after top-k retrieval.
    kept = (
        [m for m in matches if m.distance <= max_distance]
        if max_distance is not None
        else list(matches)
    )
    return QueryResult(
        video_id=query.video_id,
        gold_id=query.gold_id,
        kind=query.kind,
        rank=first_hit_rank(matches, query),
        rank_with_cutoff=first_hit_rank(kept, query),
        best_distance=min((m.distance for m in matches), default=None),
    )


def summarize(
    results: Sequence[QueryResult],
    *,
    kind: str,
    use_cutoff: bool,
    ks: Sequence[int] = DEFAULT_KS,
) -> RecallSummary:
    rows = [r for r in results if kind == "all" or r.kind == kind]
    ranks = [(r.rank_with_cutoff if use_cutoff else r.rank) for r in rows]
    n = len(ranks)
    recall = {
        k: round(sum(1 for rk in ranks if rk is not None and rk <= k) / n, 4) if n else 0.0
        for k in ks
    }
    mrr = round(sum(1 / rk for rk in ranks if rk) / n, 4) if n else 0.0
    return RecallSummary(
        kind=kind,
        cutoff="0.90" if use_cutoff else "none",
        n=n,
        recall_at_k=recall,
        mrr=mrr,
    )


def render_markdown(
    summaries: Sequence[RecallSummary],
    per_video: dict[str, list[RecallSummary]],
    config: dict,
    ks: Sequence[int],
) -> str:
    k_cols = " | ".join(f"R@{k}" for k in ks)
    lines = [
        "# Retrieval recall@k against gold annotation spans",
        "",
        f"- Embedding: `{config['embedding_model']}` · Chunking: "
        f"{config['max_words']}/{config['overlap_words']} words · "
        f"Cut-off: distance <= {config['max_distance']}",
        "- Hit = a retrieved passage's time range overlaps the gold span. "
        "Query = the gold text (annotator's wording).",
        "",
        f"| Items | Cut-off | n | {k_cols} | MRR |",
        "|---|---|---:|" + "---:|" * len(ks) + "---:|",
    ]
    for s in summaries:
        cells = " | ".join(f"{s.recall_at_k[k]:.1%}" for k in ks)
        lines.append(f"| {s.kind} | {s.cutoff} | {s.n} | {cells} | {s.mrr:.3f} |")
    pipeline_k = config["pipeline_top_k"]
    lines += [
        "",
        f"## Per video (all items, pipeline setting: k={pipeline_k} with cut-off)",
        "",
        f"| Video | n | R@{pipeline_k} no cut-off | R@{pipeline_k} with cut-off | MRR |",
        "|---|---:|---:|---:|---:|",
    ]
    for vid, (no_cut, cut) in per_video.items():
        lines.append(
            f"| `{vid}` | {no_cut.n} | {no_cut.recall_at_k[pipeline_k]:.1%} | "
            f"{cut.recall_at_k[pipeline_k]:.1%} | {cut.mrr:.3f} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tattva-retrieval-eval", description=__doc__)
    parser.add_argument(
        "--transcripts-dir", type=Path, default=Path("data/benchmarks/transcripts")
    )
    parser.add_argument(
        "--annotations-dir", type=Path, default=Path("data/benchmarks/annotations")
    )
    parser.add_argument("--out-dir", type=Path, default=Path("outputs/retrieval_eval"))
    parser.add_argument("--chroma-dir", type=Path, default=None, help="default: <out-dir>/chroma")
    parser.add_argument("--max-words", type=int, default=120)
    parser.add_argument("--overlap-words", type=int, default=20)
    parser.add_argument("--max-distance", type=float, default=0.90)
    parser.add_argument("--pipeline-top-k", type=int, default=5)
    parser.add_argument("--ks", type=int, nargs="+", default=list(DEFAULT_KS))
    args = parser.parse_args(argv)

    ks = sorted(set(args.ks) | {args.pipeline_top_k})
    max_k = max(ks)
    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    chroma_dir = args.chroma_dir or out_dir / "chroma"
    indexer = PassageIndexer(max_words=args.max_words, overlap_words=args.overlap_words)

    results: list[QueryResult] = []
    skipped: list[str] = []
    with ChromaPassageStore(chroma_dir) as store:
        for ann_path in sorted(args.annotations_dir.glob("*.json")):
            annotation = VideoAnnotation.model_validate_json(ann_path.read_text(encoding="utf-8"))
            t_path = args.transcripts_dir / f"{annotation.video_id}.json"
            queries = gold_queries(annotation)
            if not t_path.is_file() or not queries:
                skipped.append(annotation.video_id)
                continue
            transcript = Transcript.model_validate_json(t_path.read_text(encoding="utf-8"))
            indexer.load_or_index(transcript, store)
            for q in queries:
                results.append(
                    evaluate_query(store, q, max_k=max_k, max_distance=args.max_distance)
                )
            print(f"{annotation.video_id}: {len(queries)} gold items", file=sys.stderr)
        embedding_model = store.embedding_model

    if not results:
        print("No annotated videos with transcripts found.", file=sys.stderr)
        return 2

    summaries = [
        summarize(results, kind=kind, use_cutoff=cut, ks=ks)
        for kind in ("all", "key_idea", "claim")
        for cut in (False, True)
    ]
    per_video = {
        vid: [
            summarize([r for r in results if r.video_id == vid], kind="all", use_cutoff=c, ks=ks)
            for c in (False, True)
        ]
        for vid in sorted({r.video_id for r in results})
    }
    config = {
        "embedding_model": embedding_model,
        "max_words": args.max_words,
        "overlap_words": args.overlap_words,
        "max_distance": args.max_distance,
        "pipeline_top_k": args.pipeline_top_k,
        "ks": ks,
        "skipped_videos": skipped,
    }
    stem = f"retrieval_recall_{args.max_words}_{args.overlap_words}"
    (out_dir / f"{stem}.json").write_text(
        json.dumps(
            {
                "config": config,
                "summaries": [s.model_dump() for s in summaries],
                "results": [r.model_dump() for r in results],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    md = render_markdown(summaries, per_video, config, ks)
    (out_dir / f"{stem}.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
