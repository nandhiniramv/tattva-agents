"""CLI: ``tattva-indexer <transcript.json>``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pydantic import ValidationError

from tattva.gateway.models import Transcript
from tattva.indexing.chroma import ChromaPassageStore
from tattva.indexing.passages import PassageIndexer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tattva-indexer", description=__doc__)
    parser.add_argument("transcript", type=Path, help="gateway transcript JSON file")
    parser.add_argument("--persist-dir", type=Path, default=Path("data/chroma"))
    parser.add_argument("--collection", default="tattva_passages")
    parser.add_argument("--max-words", type=int, default=120)
    parser.add_argument("--overlap-words", type=int, default=20)
    args = parser.parse_args(argv)

    try:
        transcript = Transcript.model_validate_json(args.transcript.read_text(encoding="utf-8"))
        indexer = PassageIndexer(max_words=args.max_words, overlap_words=args.overlap_words)
    except (OSError, ValidationError, ValueError) as exc:
        print(f"Unable to load transcript or index settings: {exc}", file=sys.stderr)
        return 2

    with ChromaPassageStore(
        args.persist_dir,
        collection_name=args.collection,
    ) as store:
        passages = indexer.index(transcript, store)

    print(
        f"Indexed {len(passages)} passages for {transcript.video_id} "
        f"in {args.persist_dir} (collection: {args.collection})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
