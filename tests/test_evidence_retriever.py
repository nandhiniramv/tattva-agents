"""Offline tests for Component 4 (EvidenceRetriever over ChromaPassageStore)."""

from __future__ import annotations

import pytest
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

from conftest import EXAMPLE_ID, EXAMPLE_URL
from tattva.evaluation import EvidenceBundle, EvidenceRetriever
from tattva.gateway.models import CaptionTrack, Transcript, TranscriptSegment, VideoMetadata
from tattva.indexing import ChromaPassageStore, PassageIndexer
from tattva.notes.models import AttributedClaim, Citation, KeyIdea, StructuredNote


class _KeywordEmbedding(EmbeddingFunction[Documents]):
    """Deterministic 4-dim bag-of-keywords embedding for offline Chroma tests."""

    KEYWORDS = ("token", "attention", "rag", "quantization")

    def __init__(self) -> None:
        pass

    def __call__(self, input: Documents) -> Embeddings:
        vectors: list[list[float]] = []
        for text in input:
            low = text.lower()
            vec = [float(low.count(kw)) + 0.01 for kw in self.KEYWORDS]
            vectors.append(vec)
        return vectors

    @staticmethod
    def name() -> str:
        return "tattva-keyword-test-embedding"

    @staticmethod
    def build_from_config(config: dict) -> _KeywordEmbedding:
        return _KeywordEmbedding()

    def get_config(self) -> dict:
        return {}


def _make_transcript(video_id: str, texts: list[str]) -> Transcript:
    return Transcript(
        video_id=video_id,
        source_url=f"https://youtu.be/{video_id}",
        metadata=VideoMetadata(video_id=video_id, title=f"Video {video_id}"),
        track=CaptionTrack(language_code="en", language="English", is_generated=False),
        segments=[
            TranscriptSegment(index=i, start=i * 30.0, duration=30.0, text=t)
            for i, t in enumerate(texts)
        ],
    )


def _make_note(
    video_id: str, sha: str, valid_pid: str, bad_pid: str = "invented-pid"
) -> StructuredNote:
    return StructuredNote(
        video_id=video_id,
        title="AI Concepts",
        channel="Test",
        source_url=f"https://www.youtube.com/watch?v={video_id}",
        transcript_sha256=sha,
        summary="Covers RAG and quantization.",
        key_ideas=[
            KeyIdea(
                id="idea-1",
                title="RAG",
                summary="RAG retrieves relevant documents from a vector store.",
                citations=[
                    Citation(
                        passage_id=valid_pid,
                        start_seconds=30.0,
                        end_seconds=60.0,
                        timestamp_url=f"https://www.youtube.com/watch?v={video_id}&t=30s",
                    )
                ],
            )
        ],
        claims=[
            AttributedClaim(
                id="claim-1",
                statement="Quantization reduces memory usage for model deployment.",
                citations=[
                    Citation(
                        passage_id=bad_pid,
                        start_seconds=60.0,
                        end_seconds=90.0,
                        timestamp_url=f"https://www.youtube.com/watch?v={video_id}&t=60s",
                    )
                ],
            )
        ],
        model_name="fake-model",
        prompt_version="2.0",
    )


def test_retrieve_for_note_resolves_citations_detects_missing_and_isolates_video(tmp_path):
    ef = _KeywordEmbedding()
    t1 = _make_transcript(
        EXAMPLE_ID,
        [
            "Token and attention mechanisms process input tokens.",
            "RAG retrieves documents using semantic search over RAG chunks.",
            "Quantization shrinks model weights for quantization savings.",
        ],
    )
    t2 = _make_transcript("otherVid002", ["RAG quantization attention token from another video."])

    with ChromaPassageStore(tmp_path, embedding_function=ef) as store:
        p1 = PassageIndexer(max_words=10, overlap_words=0).index(t1, store)
        PassageIndexer(max_words=10, overlap_words=0).index(t2, store)

        rag_pid = p1[1].id
        note = _make_note(EXAMPLE_ID, t1.content_sha256, valid_pid=rag_pid)

        retriever = EvidenceRetriever(store, top_k=2)
        bundle = retriever.retrieve_for_note(note)

        assert isinstance(bundle, EvidenceBundle)
        assert bundle.video_id == EXAMPLE_ID
        assert len(bundle.items) == 3  # summary + idea-1 + claim-1

        by_id = bundle.by_item_id()
        idea_ev = by_id["idea-1"]
        assert idea_ev.missing_cited_ids == []
        assert [p.id for p in idea_ev.cited_passages] == [rag_pid]
        assert idea_ev.citation_in_top_k is True
        # No duplicate passage IDs in evidence_passages and strict video isolation
        ev_ids = [p.id for p in idea_ev.evidence_passages]
        assert len(ev_ids) == len(set(ev_ids))
        assert all(p.video_id == EXAMPLE_ID for p in idea_ev.evidence_passages)

        claim_ev = by_id["claim-1"]
        assert claim_ev.missing_cited_ids == ["invented-pid"]
        assert claim_ev.cited_passages == []
        assert claim_ev.citation_in_top_k is False
        # Even though the cited ID was invented, semantic search still retrieves the real passage!
        assert any("Quantization" in p.text for p in claim_ev.evidence_passages)
        assert all(p.video_id == EXAMPLE_ID for p in claim_ev.evidence_passages)


def test_retrieve_clamps_top_k_when_video_has_fewer_passages(tmp_path):
    ef = _KeywordEmbedding()
    t1 = _make_transcript(EXAMPLE_ID, ["RAG retrieves documents."])
    with ChromaPassageStore(tmp_path, embedding_function=ef) as store:
        p1 = PassageIndexer(max_words=20, overlap_words=0).index(t1, store)
        note = _make_note(EXAMPLE_ID, t1.content_sha256, valid_pid=p1[0].id, bad_pid=p1[0].id)

        retriever = EvidenceRetriever(store, top_k=10)
        bundle = retriever.retrieve_for_note(note)
        assert len(bundle.items[0].retrieved_matches) == 1


def test_retrieve_raises_clear_error_when_video_not_indexed(tmp_path):
    ef = _KeywordEmbedding()
    note = _make_note(EXAMPLE_ID, "a" * 64, valid_pid="p0")
    with ChromaPassageStore(tmp_path, embedding_function=ef) as store:
        retriever = EvidenceRetriever(store, top_k=3)
        with pytest.raises(ValueError, match="No indexed passages"):
            retriever.retrieve_for_note(note)


def test_retrieve_for_single_statement(tmp_path):
    ef = _KeywordEmbedding()
    t1 = _make_transcript(EXAMPLE_ID, ["Token attention words.", "Quantization reduces memory."])
    with ChromaPassageStore(tmp_path, embedding_function=ef) as store:
        p1 = PassageIndexer(max_words=3, overlap_words=0).index(t1, store)
        retriever = EvidenceRetriever(store, top_k=1)
        ev = retriever.retrieve_for_statement(
            EXAMPLE_ID,
            "Quantization memory",
            cited_passage_ids=[p1[1].id],
        )
        assert ev.cited_passages[0].id == p1[1].id
        assert ev.citation_in_top_k is True
        assert ev.retrieved_matches[0].passage.video_id == EXAMPLE_ID
        assert EXAMPLE_URL.startswith("https://")


def test_retrieve_flags_low_confidence_when_distance_exceeds_threshold(tmp_path):
    ef = _KeywordEmbedding()
    t1 = _make_transcript(EXAMPLE_ID, ["Token attention words."])
    with ChromaPassageStore(tmp_path, embedding_function=ef) as store:
        PassageIndexer(max_words=10, overlap_words=0).index(t1, store)
        # Very strict max_distance triggers low_confidence when no cited_passage_ids exist
        retriever = EvidenceRetriever(store, top_k=1, max_distance=0.0001)
        ev = retriever.retrieve_for_statement(EXAMPLE_ID, "Completely unrelated query")
        assert ev.low_confidence is True
        assert ev.evidence_passages == []


def test_summary_retrieval_covers_distant_sections_and_feeds_judge_and_reviser(tmp_path):
    """Summary retrieval splits sentences/clauses, caps the pool, and feeds judge & reviser."""
    from tattva.evaluation.evaluator import NotesEvaluator
    from tattva.evaluation.models import ItemEvaluation
    from tattva.pipeline.reviser import NoteReviser

    ef = _KeywordEmbedding()
    t1 = _make_transcript(
        EXAMPLE_ID,
        [
            (
                "Token embeddings encode subword token token token units cleanly "
                "across every input sequence."
            ),
            (
                "Filler segment one with unrelated background remarks that span "
                "enough words to stay separate."
            ),
            (
                "Attention heads compute attention attention attention weights in "
                "parallel across all positions."
            ),
            (
                "Filler segment two with more unrelated commentary that spans "
                "enough words to stay separate."
            ),
            "RAG pipelines index external documents for RAG RAG RAG retrieval and lookup.",
            (
                "Quantization compresses model weights via quantization quantization "
                "quantization for efficient deployment."
            ),
        ],
    )
    with ChromaPassageStore(tmp_path, embedding_function=ef) as store:
        passages = PassageIndexer(max_words=15, overlap_words=0).index(t1, store)
        note = StructuredNote(
            video_id=EXAMPLE_ID,
            title="AI Concepts",
            channel="Test",
            source_url=f"https://www.youtube.com/watch?v={EXAMPLE_ID}",
            transcript_sha256=t1.content_sha256,
            summary=(
                "The video explains token embeddings; attention heads compute weights in parallel. "
                "It also covers RAG lookup; quantization compresses weights for deployment."
            ),
            key_ideas=[
                KeyIdea(
                    id="idea-1",
                    title="Tokenization",
                    summary="Token embeddings encode subword units.",
                    citations=[
                        Citation(
                            passage_id=passages[0].id,
                            start_seconds=0.0,
                            end_seconds=30.0,
                            timestamp_url=f"https://www.youtube.com/watch?v={EXAMPLE_ID}&t=0s",
                        )
                    ],
                )
            ],
            claims=[
                AttributedClaim(
                    id="claim-1",
                    statement="Quantization compresses weights.",
                    citations=[
                        Citation(
                            passage_id=passages[-1].id,
                            start_seconds=passages[-1].start_seconds,
                            end_seconds=passages[-1].end_seconds,
                            timestamp_url=f"https://www.youtube.com/watch?v={EXAMPLE_ID}&t={int(passages[-1].start_seconds)}s",
                        )
                    ],
                )
            ],
            model_name="fake-model",
            prompt_version="2.1",
        )

        retriever = EvidenceRetriever(store, top_k=2, summary_max_passages=4)
        bundle = retriever.retrieve_for_note(note)
        by_id = bundle.by_item_id()

        # Cited-item retrieval remains bounded by top_k=2.
        assert len(by_id["idea-1"].retrieved_matches) == 2
        assert len(by_id["claim-1"].retrieved_matches) == 2

        summary_ev = by_id["summary"]
        ev_ids = [p.id for p in summary_ev.evidence_passages]
        assert len(ev_ids) == len(set(ev_ids))
        assert len(ev_ids) <= 4
        joined = " ".join(p.text.lower() for p in summary_ev.evidence_passages)
        for kw in ("token", "attention", "rag", "quantization"):
            assert kw in joined

        # Verify both judge and reviser receive all distant passages for summary.
        judge_prompts: list[str] = []
        reviser_prompts: list[str] = []

        class _FakeJudgeClient:
            model = "fake-judge"
            reasoning_effort = None

            def complete_structured(self, messages, response_model, **kwargs):
                prompt_text = " ".join(m.content for m in messages)
                judge_prompts.append(prompt_text)
                is_summary = note.summary in prompt_text
                verdict = "partially_supported" if is_summary else "supported"
                return response_model.model_validate(
                    {
                        "item_id": "summary" if is_summary else "item",
                        "grounding_verdict": verdict,
                        "citation_supports_statement": True,
                        "hedging_preserved": True,
                        "assertions": [
                            {
                                "assertion_id": "a1",
                                "assertion_text": (
                                    "The video covers token, attention, RAG, and quantization."
                                ),
                                "status": verdict,
                                "citation_supports_assertion": True,
                                "qualifier_or_number_accurate": True,
                                "speaker_attribution_accurate": True,
                                "modality_accurate": True,
                                "rationale": "Test verdict.",
                                "supporting_passage_ids": [summary_ev.evidence_passages[0].id],
                            }
                        ],
                        "rationale": "Test verdict.",
                        "best_supporting_passage_ids": [summary_ev.evidence_passages[0].id],
                        "suggested_fix": "Refine wording." if is_summary else None,
                    }
                )

        class _FakeReviserClient:
            model = "fake-reviser"
            reasoning_effort = None

            def complete_structured(self, messages, response_model, **kwargs):
                reviser_prompts.append(" ".join(m.content for m in messages))
                return response_model.model_validate(
                    {
                        "statement": note.summary,
                        "passage_ids": [],
                    }
                )

        evaluator = NotesEvaluator(_FakeJudgeClient(), max_workers=1)
        eval_report = evaluator.evaluate(
            note,
            bundle,
            video_passages=passages,
            video_duration_seconds=180.0,
        )
        assert isinstance(eval_report.items[0], ItemEvaluation)
        assert judge_prompts
        for kw in ("token", "attention", "rag", "quantization"):
            assert kw in judge_prompts[0].lower()

        reviser = NoteReviser(_FakeReviserClient())
        reviser.revise(note, bundle, eval_report)
        assert reviser_prompts
        for kw in ("token", "attention", "rag", "quantization"):
            assert kw in reviser_prompts[0].lower()


def test_summary_revision_handoff_preserves_retained_support_and_fresh_room(tmp_path):
    """Re-scoring a revised summary keeps retained supporting passages and fresh slots."""
    from tattva.evaluation.evaluator import NotesEvaluator
    from tattva.evaluation.models import AssertionEvaluation, EvaluationReport, ItemEvaluation

    ef = _KeywordEmbedding()
    t1 = _make_transcript(
        EXAMPLE_ID,
        [
            "Token embeddings encode subword token token token units cleanly across every input.",
            "Attention heads compute attention attention attention weights in parallel positions.",
            "RAG pipelines index external documents for RAG RAG RAG retrieval and lookup.",
            "Quantization compresses weights via quantization quantization quantization savings.",
        ],
    )
    with ChromaPassageStore(tmp_path, embedding_function=ef) as store:
        passages = PassageIndexer(max_words=10, overlap_words=0).index(t1, store)
        retriever = EvidenceRetriever(store, top_k=1, summary_max_passages=4)

        old_summary = (
            "The video explains token embeddings. "
            "It also mentions an unsupported claim."
        )
        revised_summary = (
            "The video explains token embeddings. "
            "It also covers RAG lookup and quantization."
        )
        prev_item = retriever.retrieve_for_statement(
            EXAMPLE_ID,
            old_summary,
            item_id="summary",
            item_kind="summary",
        )
        retained_passage = passages[0]
        assert retained_passage.id in [p.id for p in prev_item.evidence_passages]

        # Simulate fresh retrieval on revised summary that drops the retained token passage.
        fresh_item_without_token = prev_item.model_copy(
            update={
                "statement": revised_summary,
                "evidence_passages": [passages[2], passages[3], passages[1]],
            }
        )
        prev_eval = ItemEvaluation(
            item_id="summary",
            item_kind="summary",
            statement=old_summary,
            speaker_hedging=True,
            citation_checks=[],
            deterministic_citations_valid=True,
            citation_supports_statement=True,
            grounding_verdict="partially_supported",
            hedging_preserved=True,
            assertions=[
                AssertionEvaluation(
                    assertion_id="a1",
                    assertion_text="The video explains token embeddings.",
                    status="supported",
                    citation_supports_assertion=True,
                    qualifier_or_number_accurate=True,
                    speaker_attribution_accurate=True,
                    modality_accurate=True,
                    rationale="Supported by token passage.",
                    supporting_passage_ids=[retained_passage.id],
                ),
                AssertionEvaluation(
                    assertion_id="a2",
                    assertion_text="It also mentions an unsupported claim.",
                    status="unsupported",
                    citation_supports_assertion=False,
                    qualifier_or_number_accurate=True,
                    speaker_attribution_accurate=True,
                    modality_accurate=True,
                    rationale="Unsupported.",
                    supporting_passage_ids=[],
                ),
            ],
            rationale="One assertion supported, one unsupported.",
            best_supporting_passage_ids=[retained_passage.id],
            suggested_fix="Replace unsupported claim.",
            needs_revision=True,
        )

        merged = retriever.merge_revised_summary_evidence(
            fresh_item=fresh_item_without_token,
            previous_item=prev_item,
            previous_evaluation=prev_eval,
            revised_summary=revised_summary,
        )
        merged_ids = [p.id for p in merged.evidence_passages]
        assert len(merged_ids) == len(set(merged_ids))
        assert len(merged_ids) <= 4
        # Retained passage survived the handoff, and fresh passages for changed assertions fit too.
        assert retained_passage.id in merged_ids
        assert passages[2].id in merged_ids
        assert passages[3].id in merged_ids

        # Re-evaluating with only_item_ids={"summary"} re-judges against merged evidence.
        seen_prompts: list[str] = []

        class _RejudgeClient:
            model = "fake-judge"
            reasoning_effort = None

            def complete_structured(self, messages, response_model, **kwargs):
                seen_prompts.append(" ".join(m.content for m in messages))
                return response_model.model_validate(
                    {
                        "item_id": "summary",
                        "grounding_verdict": "supported",
                        "citation_supports_statement": True,
                        "hedging_preserved": True,
                        "assertions": [
                            {
                                "assertion_id": "a1",
                                "assertion_text": "The video explains token embeddings.",
                                "status": "supported",
                                "citation_supports_assertion": True,
                                "qualifier_or_number_accurate": True,
                                "speaker_attribution_accurate": True,
                                "modality_accurate": True,
                                "rationale": "Retained passage present.",
                                "supporting_passage_ids": [retained_passage.id],
                            }
                        ],
                        "rationale": "All assertions supported.",
                        "best_supporting_passage_ids": [retained_passage.id],
                        "suggested_fix": None,
                    }
                )

        base_note = _make_note(EXAMPLE_ID, t1.content_sha256, valid_pid=passages[0].id)
        revised_note = base_note.model_copy(update={"summary": revised_summary})
        prev_idea = ItemEvaluation(
            item_id="idea-1",
            item_kind="idea",
            statement="RAG",
            speaker_hedging=False,
            citation_checks=[],
            deterministic_citations_valid=True,
            citation_supports_statement=True,
            grounding_verdict="supported",
            hedging_preserved=True,
            assertions=[],
            rationale="Supported.",
            best_supporting_passage_ids=[passages[0].id],
            suggested_fix=None,
            needs_revision=False,
        )
        prev_claim = prev_idea.model_copy(
            update={"item_id": "claim-1", "item_kind": "claim", "statement": "Claim"}
        )
        prev_report = EvaluationReport(
            video_id=EXAMPLE_ID,
            transcript_sha256=t1.content_sha256,
            pipeline_mode="pipeline_b",
            judge_model="fake-judge",
            judge_prompt_version="2.0",
            items=[prev_eval, prev_idea, prev_claim],
            total_items=3,
            supported_count=2,
            partially_supported_count=1,
            unsupported_count=0,
            total_claims=1,
            unsupported_claims_count=0,
            total_citations=2,
            valid_citations_count=2,
            groundedness=2 / 3,
            attribution_accuracy=1.0,
            unsupported_claim_rate=0.0,
            passed_gate=False,
            failing_item_ids=["summary"],
            expected_items=3,
            scored_items_count=3,
        )
        bundle = EvidenceBundle(
            video_id=EXAMPLE_ID,
            transcript_sha256=t1.content_sha256,
            top_k=1,
            items=[merged],
        )
        re_eval = NotesEvaluator(_RejudgeClient(), max_workers=1).evaluate(
            revised_note,
            bundle,
            video_passages=passages,
            video_duration_seconds=120.0,
            previous_evaluation=prev_report,
            only_item_ids={"summary"},
        )
        assert seen_prompts
        assert "token embeddings encode subword" in seen_prompts[0].lower()
        assert re_eval.items[0].grounding_verdict == "supported"
        assert re_eval.passed_gate is True


def test_pilot2_summary_regression_control(tmp_path):
    """Offline regression control modeled on Pilot 2's supported multi-sentence summary."""
    ef = _KeywordEmbedding()
    t1 = _make_transcript(
        "LPZh9BOjkQs",
        [
            "Token next-word token probability distribution drives dialogue generation.",
            "Filler segment with unrelated remarks spanning enough words to stay separate.",
            "RAG backpropagation and human feedback train and refine the parameters.",
            "Attention layers and feed-forward attention layers process text in parallel.",
            "Quantization and emergent behavior make the resulting behavior hard to interpret.",
        ],
    )
    with ChromaPassageStore(tmp_path, embedding_function=ef) as store:
        PassageIndexer(max_words=15, overlap_words=0).index(t1, store)
        retriever = EvidenceRetriever(store, top_k=3, summary_max_passages=15)
        pilot2_summary = (
            "The video explains that a large language model predicts a probability "
            "distribution over the next token, and chatbots apply it to a growing dialogue. "
            "It describes how parameters are learned with RAG backpropagation and refined "
            "with human feedback. It then outlines how transformers use attention and "
            "feed-forward layers, and notes that quantization and emergent behavior are "
            "hard to interpret."
        )
        ev = retriever.retrieve_for_statement(
            "LPZh9BOjkQs",
            pilot2_summary,
            item_id="summary",
            item_kind="summary",
        )
        assert len(ev.evidence_passages) <= 15
        joined = " ".join(p.text.lower() for p in ev.evidence_passages)
        for kw in ("token", "backpropagation", "attention", "emergent"):
            assert kw in joined


def _idea(idea_id: str, video_id: str, passages) -> KeyIdea:
    return KeyIdea(
        id=idea_id,
        title=idea_id,
        summary=f"{idea_id} summary.",
        citations=[
            Citation(
                passage_id=p.id,
                start_seconds=p.start_seconds,
                end_seconds=p.end_seconds,
                timestamp_url=p.timestamp_url,
            )
            for p in passages
        ],
    )


def _long_video(tmp_path, store):
    texts = [f"Filler talk number {i} with no keywords at all here." for i in range(12)]
    texts[0] = "Token token token generation basics."
    t = _make_transcript("longVid0001", texts)
    passages = PassageIndexer(max_words=10, overlap_words=0).index(t, store)
    assert len(passages) == 12
    return t, passages


def test_summary_evidence_adds_key_idea_citations_across_the_talk(tmp_path):
    with ChromaPassageStore(tmp_path, embedding_function=_KeywordEmbedding()) as store:
        t, passages = _long_video(tmp_path, store)
        note = _make_note(t.video_id, t.content_sha256, passages[0].id).model_copy(
            update={
                "summary": "The talk covers token generation.",
                "key_ideas": [
                    _idea("idea-1", t.video_id, [passages[11], passages[5]]),
                    _idea("idea-2", t.video_id, [passages[8], passages[5]]),
                ],
                "claims": [],
            }
        )
        retriever = EvidenceRetriever(store, top_k=1, summary_max_passages=2)
        summary = retriever.retrieve_for_note(note).by_item_id()["summary"]

        ids = [p.id for p in summary.evidence_passages]
        # Late passages no summary query would retrieve are now in the judge's evidence.
        for p in (passages[5], passages[8], passages[11]):
            assert p.id in ids
        assert len(ids) == len(set(ids))
        assert summary.idea_context_passage_ids == [passages[11].id, passages[8].id, passages[5].id]
        starts = [p.start_seconds for p in summary.evidence_passages]
        assert starts == sorted(starts)  # talk order
        assert summary.cited_passage_ids == []  # attribution checks are unaffected

        capped = EvidenceRetriever(
            store, top_k=1, summary_max_passages=2, summary_idea_max_passages=2
        ).retrieve_for_note(note).by_item_id()["summary"]
        assert capped.idea_context_passage_ids == [passages[11].id, passages[8].id]

        off = EvidenceRetriever(
            store, top_k=1, summary_max_passages=2, summary_idea_max_passages=0
        ).retrieve_for_note(note).by_item_id()["summary"]
        assert off.idea_context_passage_ids == []
        assert len(off.evidence_passages) <= 2  # retrieval cap only, no idea passages added


def test_revised_summary_merge_keeps_retrieval_cap_and_readds_idea_passages(tmp_path):
    with ChromaPassageStore(tmp_path, embedding_function=_KeywordEmbedding()) as store:
        t, passages = _long_video(tmp_path, store)
        retriever = EvidenceRetriever(store, top_k=1, summary_max_passages=2)
        base = retriever.retrieve_for_statement(
            t.video_id, "Token generation.", item_id="summary", item_kind="summary"
        )
        # Filler passages embed identically, so retrieval ties are arbitrary: pick idea and
        # stale passages that this retrieval did not return.
        retrieved = {p.id for p in base.evidence_passages}
        spare = [p for p in passages if p.id not in retrieved]
        new_ctx, stale = spare[:2], spare[2]
        fresh = retriever.with_idea_passages(base, new_ctx)
        prev = retriever.with_idea_passages(base, [stale])

        merged = retriever.merge_revised_summary_evidence(
            fresh_item=fresh,
            previous_item=prev,
            previous_evaluation=None,
            revised_summary="Token generation.",
        )
        ids = [p.id for p in merged.evidence_passages]
        assert new_ctx[0].id in ids and new_ctx[1].id in ids
        assert stale.id not in ids  # stale idea context from before revision is dropped
        assert merged.idea_context_passage_ids == [new_ctx[0].id, new_ctx[1].id]
        assert len([i for i in ids if i not in merged.idea_context_passage_ids]) <= 2
