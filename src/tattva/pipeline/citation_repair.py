"""Deterministic citation repair for Pipeline B (no LLM call, no rewording).

Human labels showed the judge's citation failures were almost all *incomplete* citations:
the statement was accurate and the cited passage backed most of it, but one assertion was
backed only by a neighbouring passage the note did not cite. The judge already names the
passage that supports each assertion, so such an item is fixed by adding that passage to
its citations instead of rewriting the statement. The repaired item is re-judged like any
revised item, so the judge still has to confirm the new citation.

An item is repaired only when the judge found every assertion ``supported`` with hedging
preserved and valid existing citations, its cited passages already back at least one
assertion (so the citation is incomplete, not wrong), and every uncited assertion names a
supporting passage from the item's evidence that the note does not already cite. Anything
else, including a wholly wrong citation, goes to the LLM reviser as before.
"""

from __future__ import annotations

from tattva.evaluation.models import EvidenceBundle, EvidenceItem, ItemEvaluation
from tattva.notes.generator import _citation_from_passage
from tattva.notes.models import Citation, StructuredNote


def citation_repair_passages(item: ItemEvaluation, evidence: EvidenceItem | None) -> list[str]:
    """Passage IDs to add to ``item``'s citations, or ``[]`` if it cannot be repaired."""
    if (
        evidence is None
        or item.item_kind == "summary"
        or not item.needs_revision
        or item.evaluation_error is not None
        or item.grounding_verdict != "supported"
        or not item.hedging_preserved
        or not item.deterministic_citations_valid
        or not item.assertions
        or any(a.status != "supported" for a in item.assertions)
    ):
        return []
    uncited = [a for a in item.assertions if not a.citation_supports_assertion]
    if not uncited or len(uncited) == len(item.assertions):
        # Nothing missing, or the cited passages back nothing at all: that is a wrong
        # citation, which the reviser replaces rather than this step appending to it.
        return []
    available = {p.id for p in evidence.evidence_passages}
    already = set(evidence.cited_passage_ids)
    to_add: list[str] = []
    for assertion in uncited:
        new = [
            pid
            for pid in assertion.supporting_passage_ids
            if pid in available and pid not in already
        ]
        if not new:
            return []  # this assertion has no new passage to cite: needs a real revision
        for pid in new:
            if pid not in to_add:
                to_add.append(pid)
    return to_add


def _with_added(citations: list[Citation], add: list[Citation]) -> list[Citation]:
    return sorted([*citations, *add], key=lambda c: (c.start_seconds, c.passage_id))


def repair_citations(
    note: StructuredNote, evidence: EvidenceBundle, items: list[ItemEvaluation]
) -> tuple[StructuredNote, list[str]]:
    """Add the judge's supporting passages to incompletely cited items.

    Returns the updated note and the IDs of the items that were repaired.
    """
    ev_by_id = evidence.by_item_id()
    plan = {
        it.item_id: ids
        for it in items
        if (ids := citation_repair_passages(it, ev_by_id.get(it.item_id)))
    }
    if not plan:
        return note, []

    def added(item_id: str, statement: str) -> list[Citation]:
        passages = {p.id: p for p in ev_by_id[item_id].evidence_passages}
        return [_citation_from_passage(passages[pid], statement) for pid in plan[item_id]]

    ideas = [
        idea.model_copy(
            update={"citations": _with_added(idea.citations, added(idea.id, idea.summary))}
        )
        if idea.id in plan
        else idea
        for idea in note.key_ideas
    ]
    claims = [
        claim.model_copy(
            update={"citations": _with_added(claim.citations, added(claim.id, claim.statement))}
        )
        if claim.id in plan
        else claim
        for claim in note.claims
    ]
    repaired = [i.id for i in note.key_ideas if i.id in plan] + [
        c.id for c in note.claims if c.id in plan
    ]
    return note.model_copy(update={"key_ideas": ideas, "claims": claims}), repaired
