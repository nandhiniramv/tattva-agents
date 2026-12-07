"""Per-assertion citation accuracy and Pipeline B's deterministic citation repair."""

from __future__ import annotations

import re

from tattva.evaluation import EvidenceRetriever, NotesEvaluator
from tattva.evaluation.assertion_metrics import compute_assertion_metrics
from tattva.evaluation.models import AssertionEvaluation, EvidenceItem, ItemEvaluation
from tattva.indexing.models import Passage
from tattva.notes.checkpoints import SectionCheckpointStore
from tattva.notes.generator import NotesGenerator
from tattva.pipeline import NoteReviser, TattvaPipeline, create_sqlite_checkpointer
from tattva.pipeline.citation_repair import citation_repair_passages
from test_pipeline import (
    ScriptedLLM,
    _always_vs_usually_judge,
    _revising_gen,
    _setup_store,
)


def _a(aid: str, *, cited: bool, status: str = "supported", support=("p2",)):
    return AssertionEvaluation(
        assertion_id=aid,
        assertion_text=f"Assertion {aid}.",
        status=status,
        citation_supports_assertion=cited,
        rationale="r",
        supporting_passage_ids=list(support),
    )


def _item(assertions, *, kind="claim", verdict="supported", needs_revision=True, **kw):
    return ItemEvaluation(
        item_id="claim-1" if kind != "summary" else "summary",
        item_kind=kind,
        statement="S.",
        deterministic_citations_valid=kw.pop("valid", True),
        citation_supports_statement=False,
        grounding_verdict=verdict,
        assertions=assertions,
        rationale="r",
        needs_revision=needs_revision,
        **kw,
    )


def _passage(pid: str) -> Passage:
    return Passage(
        id=pid, video_id="v", text=f"text {pid}", start_seconds=0, end_seconds=10,
        segment_start_index=0, segment_end_index=0, transcript_sha256="s",
        source_url="u", timestamp_url="u",
    )


def _evidence(cited=("p1",)) -> EvidenceItem:
    return EvidenceItem(
        item_id="claim-1", item_kind="claim", statement="S.", cited_passage_ids=list(cited),
        evidence_passages=[_passage("p1"), _passage("p2"), _passage("p3")],
    )


# --- Step 1: per-assertion citation accuracy ----------------------------------------------


def test_assertion_citation_accuracy_gives_partial_credit_and_skips_summaries():
    items = [
        _item([_a("a1", cited=True), _a("a2", cited=True), _a("a3", cited=False)]),
        _item([_a("s1", cited=False)], kind="summary"),  # summaries have no citations
    ]
    m = compute_assertion_metrics(items)
    assert m.cited_item_assertions == 3 and m.citation_supported_assertions_count == 2
    assert m.assertion_citation_accuracy == round(2 / 3, 4)
    assert compute_assertion_metrics([]).assertion_citation_accuracy == 0.0


# --- Step 2: which items are repairable ----------------------------------------------------


def test_incomplete_citation_is_repairable_with_the_judges_passage():
    item = _item([_a("a1", cited=True, support=("p1",)), _a("a2", cited=False)])
    assert citation_repair_passages(item, _evidence()) == ["p2"]


def test_items_that_need_a_real_revision_are_not_repaired():
    ev = _evidence()
    ok, missing = _a("a1", cited=True, support=("p1",)), _a("a2", cited=False)
    cases = {
        "partial assertion": _item([ok, _a("a2", cited=False, status="partially_supported")]),
        "partial verdict": _item([ok, missing], verdict="partially_supported"),
        "hedging dropped": _item([ok, missing], hedging_preserved=False),
        "bad existing citation": _item([ok, missing], valid=False),
        "wrong citation (nothing cited backs it)": _item([missing]),
        "support already cited": _item([ok, _a("a2", cited=False, support=("p1",))]),
        "support outside evidence": _item([ok, _a("a2", cited=False, support=("zz",))]),
        "summary": _item([ok, missing], kind="summary"),
        "passing item": _item([ok, missing], needs_revision=False),
        "unscored": _item([ok, missing], evaluation_error="429"),
    }
    for name, item in cases.items():
        assert citation_repair_passages(item, ev) == [], name
    assert citation_repair_passages(_item([ok, missing]), None) == []


# --- Step 2: end to end in Pipeline B ------------------------------------------------------

CLAIM = "Statement to verify:\nPost-training quantization"


def _incomplete_citation_judge(messages, response_model):
    """claim-1 is accurate, but its second assertion is backed only by a retrieved passage."""
    user = messages[1].content
    if CLAIM not in user:
        return _always_vs_usually_judge(messages, response_model)
    cited = re.search(r"\[(E\d+) \| CITED", user).group(1)
    retrieved = re.search(r"\[(E\d+) \| RETRIEVED", user)
    second_cited = retrieved is None  # after repair every supporting passage is cited
    return {
        "grounding_verdict": "supported",
        "citation_supports_statement": second_cited,
        "hedging_preserved": True,
        "assertions": [
            {
                "assertion_id": "a1", "assertion_text": "PTQ reduces weight memory.",
                "status": "supported", "citation_supports_assertion": True,
                "rationale": "Cited.", "supporting_passage_ids": [cited],
            },
            {
                "assertion_id": "a2", "assertion_text": "It relates to RAG search.",
                "status": "supported", "citation_supports_assertion": second_cited,
                "rationale": "Backed by the neighbouring passage.",
                "supporting_passage_ids": [retrieved.group(1) if retrieved else cited],
            },
        ],
        "rationale": "Accurate; one assertion's passage is not cited.",
        "best_supporting_passage_ids": [cited],
        "suggested_fix": None if second_cited else "Cite the neighbouring passage too.",
    }


def _run_b(tmp_path, *, citation_repair: bool):
    t, store, passages = _setup_store(tmp_path)
    checkpointer, conn = create_sqlite_checkpointer(tmp_path / "lg.sqlite")
    gen = ScriptedLLM(_revising_gen)
    try:
        pipeline = TattvaPipeline(
            generator=NotesGenerator(gen, checkpoint_store=SectionCheckpointStore(tmp_path)),
            retriever=EvidenceRetriever(store, top_k=2),
            evaluator=NotesEvaluator(ScriptedLLM(_incomplete_citation_judge, model="fake-judge")),
            reviser=NoteReviser(gen),
            checkpointer=checkpointer,
            citation_repair=citation_repair,
        )
        draft = pipeline.run_baseline_a(t, passages)["draft"]
        state = pipeline.run_pipeline_b(t, passages, initial_draft=draft)
    finally:
        conn.close()
        store.close()
    return draft, state, gen


def test_pipeline_b_repairs_citation_without_rewording(tmp_path):
    draft, state, gen = _run_b(tmp_path, citation_repair=True)

    assert "repair_citations:claim-1" in state["audit_log"]
    claim = state["final_note"].claims[0]
    assert claim.statement == draft.claims[0].statement  # not reworded
    assert len(claim.citations) == len(draft.claims[0].citations) + 1
    assert gen.calls.count("RevisedItemPayload") == 1  # only idea-1 went to the LLM reviser
    final = {it.item_id: it for it in state["evaluation"].items}
    assert final["claim-1"].citation_supports_statement  # re-judged and confirmed
    assert not claim.flagged


def test_citation_repair_can_be_switched_off(tmp_path):
    _, state, gen = _run_b(tmp_path, citation_repair=False)
    assert not any(a.startswith("repair_citations") for a in state["audit_log"])
    assert gen.calls.count("RevisedItemPayload") == 2  # claim-1 rewritten by the LLM instead
