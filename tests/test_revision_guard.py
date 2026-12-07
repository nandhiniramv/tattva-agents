"""No-regression guard: a rewrite that scores worse than the original is put back."""

from __future__ import annotations

from tattva.evaluation import EvidenceRetriever, NotesEvaluator
from tattva.notes.checkpoints import SectionCheckpointStore
from tattva.notes.generator import NotesGenerator
from tattva.pipeline import NoteReviser, TattvaPipeline, create_sqlite_checkpointer
from tattva.pipeline.reviser import _REVISE_SYSTEM_PROMPT
from tattva.pipeline.revision_guard import revision_regressed
from test_citation_repair import _a, _item
from test_pipeline import (
    ScriptedLLM,
    _always_vs_usually_judge,
    _revising_gen,
    _setup_store,
)

REVISED_IDEA = "Statement to verify:\nRAG: RAG usually uses"


def _rewrite_made_worse_judge(messages, response_model):
    """The draft idea is partially supported; the rewrite is judged contradicted."""
    if REVISED_IDEA not in messages[1].content:
        return _always_vs_usually_judge(messages, response_model)
    return {
        "grounding_verdict": "contradicted",
        "citation_supports_statement": False,
        "hedging_preserved": True,
        "assertions": [
            {
                "assertion_id": "a1", "assertion_text": "RAG usually uses vector databases.",
                "status": "contradicted", "citation_supports_assertion": False,
                "rationale": "Scripted as worse.", "supporting_passage_ids": ["E0"],
            }
        ],
        "rationale": "Scripted as worse.",
        "best_supporting_passage_ids": ["E0"],
        "suggested_fix": None,
    }


def _run_b(tmp_path, judge, *, revision_guard=True):
    t, store, passages = _setup_store(tmp_path)
    checkpointer, conn = create_sqlite_checkpointer(tmp_path / "lg.sqlite")
    gen = ScriptedLLM(_revising_gen)
    judge_llm = ScriptedLLM(judge, model="fake-judge")
    try:
        pipeline = TattvaPipeline(
            generator=NotesGenerator(gen, checkpoint_store=SectionCheckpointStore(tmp_path)),
            retriever=EvidenceRetriever(store, top_k=2),
            evaluator=NotesEvaluator(judge_llm),
            reviser=NoteReviser(gen),
            checkpointer=checkpointer,
            revision_guard=revision_guard,
        )
        draft = pipeline.run_baseline_a(t, passages)["draft"]
        calls_before = len(judge_llm.calls)
        state = pipeline.run_pipeline_b(t, passages, initial_draft=draft)
    finally:
        conn.close()
        store.close()
    return draft, state, len(judge_llm.calls) - calls_before


def test_worse_rewrite_is_put_back_and_flagged(tmp_path):
    draft, state, judge_calls = _run_b(tmp_path, _rewrite_made_worse_judge)

    assert "keep_original:idea-1" in state["audit_log"]
    idea = state["final_note"].key_ideas[0]
    assert idea.summary == draft.key_ideas[0].summary  # original text back
    assert idea.citations == draft.key_ideas[0].citations
    assert idea.flagged  # the original still fails, so it is flagged as before
    final = {it.item_id: it for it in state["evaluation"].items}
    assert final["idea-1"].grounding_verdict == "partially_supported"
    assert state["evaluation"].contradicted_count == 0
    assert judge_calls == 3 + 1  # pass 1 + the one re-judge; the guard makes no calls


def test_better_rewrite_is_kept(tmp_path):
    _, state, _ = _run_b(tmp_path, _always_vs_usually_judge)
    assert not any(a.startswith("keep_original") for a in state["audit_log"])
    assert "usually" in state["final_note"].key_ideas[0].summary


def test_guard_can_be_switched_off(tmp_path):
    _, state, _ = _run_b(tmp_path, _rewrite_made_worse_judge, revision_guard=False)
    assert not any(a.startswith("keep_original") for a in state["audit_log"])
    final = {it.item_id: it for it in state["evaluation"].items}
    assert final["idea-1"].grounding_verdict == "contradicted"


def test_revision_regressed_compares_verdicts():
    ok = [_a("a1", cited=True)]
    partial = _item(ok, verdict="partially_supported")
    assert revision_regressed(partial, _item(ok, verdict="contradicted"))
    assert revision_regressed(partial, _item(ok, verdict="unsupported"))
    assert revision_regressed(_item(ok, verdict="supported"), partial)
    assert not revision_regressed(partial, _item(ok, verdict="partially_supported"))  # tie
    assert not revision_regressed(partial, _item(ok, verdict="supported"))
    assert revision_regressed(partial, _item(ok, evaluation_error="429"))  # unscored rewrite
    assert not revision_regressed(_item(ok, evaluation_error="429"), partial)


def test_reviser_prompt_asks_for_minimal_edits():
    assert "SMALLEST edit" in _REVISE_SYSTEM_PROMPT
    assert "word for word" in _REVISE_SYSTEM_PROMPT
    assert "never add a topic" in _REVISE_SYSTEM_PROMPT
    assert "Add nothing beyond what your input states" in _REVISE_SYSTEM_PROMPT
    assert "Use only what the speaker says" not in _REVISE_SYSTEM_PROMPT
