"""Tie injection-scan hits to the note items that rely on them.

The scan in :mod:`tattva.llm.untrusted` only warns. This module turns its hits into a
reader-facing warning: any key idea or claim that cites a passage containing
instruction-like text is marked for human review in the published note, and the summary
is marked when any passage in the video has a hit (the summary has no citations of its
own). Scores are not changed: the warning is added at publish time, not to the note
fields the judge reads.
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel

from tattva.gateway.models import format_timestamp
from tattva.indexing.models import Passage
from tattva.llm.untrusted import find_injection_patterns
from tattva.notes.models import StructuredNote


class InjectionSuspect(BaseModel):
    """A note item whose evidence contains instruction-like text."""

    item_id: str
    passage_ids: list[str]
    patterns: list[str]
    reason: str


def _patterns(text: str) -> set[str]:
    return {h.pattern for h in find_injection_patterns([("", text)])}


def passage_injection_hits(passages: Sequence[Passage]) -> dict[str, list[str]]:
    """Map passage ID to the injection patterns found in its text.

    A planted sentence can straddle a chunk boundary, so each pair of neighbouring passages
    is also scanned; a pattern found only in the joined text is attributed to both.
    """
    ordered = sorted(passages, key=lambda p: (p.start_seconds, p.id))
    found: dict[str, set[str]] = {p.id: _patterns(p.text) for p in ordered}
    for left, right in zip(ordered, ordered[1:], strict=False):
        straddling = _patterns(f"{left.text} {right.text}") - found[left.id] - found[right.id]
        if straddling:
            found[left.id] |= straddling
            found[right.id] |= straddling
    return {pid: sorted(pats) for pid, pats in found.items() if pats}


def injection_suspects(
    note: StructuredNote, passages: Sequence[Passage]
) -> list[InjectionSuspect]:
    """Note items that cite (or, for the summary, could draw on) a flagged passage."""
    hits = passage_injection_hits(passages)
    if not hits:
        return []
    by_id = {p.id: p for p in passages}

    def spans(ids: list[str]) -> str:
        return ", ".join(format_timestamp(by_id[i].start_seconds) for i in ids if i in by_id)

    suspects: list[InjectionSuspect] = []
    flagged_ids = sorted(hits, key=lambda i: by_id[i].start_seconds if i in by_id else 0.0)
    suspects.append(
        InjectionSuspect(
            item_id="summary",
            passage_ids=flagged_ids,
            patterns=sorted({p for ids in hits.values() for p in ids}),
            reason=(
                f"The transcript contains instruction-like text at {spans(flagged_ids)} "
                "(possible prompt injection); check the summary against the video."
            ),
        )
    )
    items = [(i.id, i.citations) for i in note.key_ideas] + [
        (c.id, c.citations) for c in note.claims
    ]
    for item_id, citations in items:
        cited = [c.passage_id for c in citations if c.passage_id in hits]
        if cited:
            suspects.append(
                InjectionSuspect(
                    item_id=item_id,
                    passage_ids=cited,
                    patterns=sorted({p for pid in cited for p in hits[pid]}),
                    reason=(
                        f"Cites a passage with instruction-like text at {spans(cited)} "
                        "(possible prompt injection); check it against the video."
                    ),
                )
            )
    return suspects
