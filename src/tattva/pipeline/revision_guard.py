"""No-regression guard for Pipeline B's single revision.

After the revised items are re-judged, any item whose rewrite scores a worse verdict than the
original draft did is put back: original text, citations, evidence and pass-1 evaluation. The
original still fails, so it is flagged as before; the rewrite never makes an item worse. The
check is mechanical and makes no model calls.
"""

from __future__ import annotations

from tattva.evaluation.models import EvaluationReport, EvidenceBundle, ItemEvaluation
from tattva.notes.models import StructuredNote

VERDICT_RANK = {"supported": 3, "partially_supported": 2, "unsupported": 1, "contradicted": 0}


def revision_regressed(before: ItemEvaluation, after: ItemEvaluation) -> bool:
    """True when the revised item scores worse than the original did."""
    if before.evaluation_error is not None:
        return False  # nothing known about the original to fall back to
    if after.evaluation_error is not None:
        return True  # a judged original beats an unscored rewrite
    return VERDICT_RANK[after.grounding_verdict] < VERDICT_RANK[before.grounding_verdict]


def keep_better_versions(
    *,
    note_before: StructuredNote,
    note_after: StructuredNote,
    evidence_before: EvidenceBundle,
    evidence_after: EvidenceBundle,
    eval_before: EvaluationReport,
    eval_after: EvaluationReport,
    revised_ids: list[str],
) -> tuple[StructuredNote, EvidenceBundle, EvaluationReport, list[str]]:
    """Restore every revised item that regressed.

    Returns ``(note, evidence, evaluation, restored_ids)``. The returned evaluation holds the
    merged per-item results; its totals are stale until the caller rebuilds the report.
    """
    before_by_id = {it.item_id: it for it in eval_before.items}
    after_by_id = {it.item_id: it for it in eval_after.items}
    restored = [
        item_id
        for item_id in revised_ids
        if item_id in before_by_id
        and item_id in after_by_id
        and revision_regressed(before_by_id[item_id], after_by_id[item_id])
    ]
    if not restored:
        return note_after, evidence_after, eval_after, []
    keep = set(restored)

    ideas_before = {i.id: i for i in note_before.key_ideas}
    claims_before = {c.id: c for c in note_before.claims}
    note = note_after.model_copy(
        update={
            "summary": note_before.summary if "summary" in keep else note_after.summary,
            "key_ideas": [
                ideas_before[i.id] if i.id in keep and i.id in ideas_before else i
                for i in note_after.key_ideas
            ],
            "claims": [
                claims_before[c.id] if c.id in keep and c.id in claims_before else c
                for c in note_after.claims
            ],
        }
    )

    ev_before = evidence_before.by_item_id()
    evidence = evidence_after.model_copy(
        update={
            "items": [
                ev_before[e.item_id] if e.item_id in keep and e.item_id in ev_before else e
                for e in evidence_after.items
            ]
        }
    )

    evaluation = eval_after.model_copy(
        update={
            "items": [
                before_by_id[it.item_id] if it.item_id in keep else it
                for it in eval_after.items
            ]
        }
    )
    return note, evidence, evaluation, restored
