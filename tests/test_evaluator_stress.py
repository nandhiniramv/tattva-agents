"""Regression fixtures (MDUYSMJmi8A) and evaluator stress tests for false passes."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from tattva.evaluation.evaluator import NotesEvaluator
from tattva.evaluation.models import EvidenceBundle, EvidenceItem
from tattva.gateway.models import CaptionTrack, Transcript, TranscriptSegment, VideoMetadata
from tattva.gateway.url import timestamp_url
from tattva.indexing.models import Passage
from tattva.llm.client import LLMMessage, LLMResponse
from tattva.notes.checkpoints import SectionCheckpointStore
from tattva.notes.generator import NotesGenerator
from tattva.notes.models import (
    AttributedClaim,
    Citation,
    KeyIdea,
    MergedNotePayload,
    SectionNotePayload,
    StructuredNote,
)
from tattva.pipeline.graph import TattvaPipeline
from tattva.pipeline.reviser import NoteReviser, RevisedItemPayload

UBER_VIDEO_ID = "MDUYSMJmi8A"
UBER_SHA256 = "f6e14beed96800932f340bb3aebe87e855fd7efa337d1da84912018f192f3a5b"

# Fixed source-annotated key ideas for the MDUYSMJmi8A Uber AI infra regression fixture.
UBER_FIXTURE_KEY_IDEAS: tuple[tuple[str, float, str], ...] = (
    (
        "plat-1",
        360.0,
        "Uber's earlier developer and service infrastructure laid the groundwork for AI agents.",
    ),
    (
        "aiguard-2",
        1408.6,
        "AI Guard middleware on Model Gateway checks requests/responses for sensitive content.",
    ),
    (
        "tiers-3",
        1460.5,
        "Model Gateway tracks caller attribution and enforces project/user token spend tiers.",
    ),
    (
        "harness-4",
        2289.0,
        "Shared skill marketplace updates configuration across agent harnesses automatically.",
    ),
    (
        "minion-5",
        3053.6,
        "Around 15% of production PRs went through Minion at the time, including Slack-to-PR.",
    ),
    (
        "review-6",
        3550.0,
        "Engineers must review every merge today; auto-landing low-risk PRs is only proposed.",
    ),
    (
        "testing-7",
        3641.0,
        "Slate routes test accounts, Match Guard checks live-request combos, Capri replays events.",
    ),
    (
        "delivery-8",
        5044.0,
        "AI groups related work and fills missing tags to measure end-to-end feature delivery.",
    ),
    (
        "support-9",
        5349.0,
        "Policy conversion cut from weeks to days; synthetic evals aid verification.",
    ),
)


class _ScriptedJudgeLLM:
    def __init__(self, handler: Callable[[list[LLMMessage], type[Any]], dict[str, Any]]):
        self.model = "fake-stress-judge"
        self.handler = handler
        self.calls: list[str] = []

    def complete(self, messages: list[LLMMessage], **kwargs: Any) -> LLMResponse:
        raise NotImplementedError

    def complete_structured(
        self,
        messages: list[LLMMessage],
        response_model: type[Any],
        **kwargs: Any,
    ) -> Any:
        self.calls.append(response_model.__name__)
        return response_model.model_validate(self.handler(messages, response_model))


def _uber_passage(pid: str, start: float, end: float, text: str) -> Passage:
    return Passage(
        id=pid,
        video_id=UBER_VIDEO_ID,
        transcript_sha256=UBER_SHA256,
        segment_start_index=0,
        segment_end_index=1,
        start_seconds=start,
        end_seconds=end,
        text=text,
        source_url=timestamp_url(UBER_VIDEO_ID, start),
        timestamp_url=timestamp_url(UBER_VIDEO_ID, start),
    )


def _cite(passage: Passage, quote: str | None = None) -> Citation:
    return Citation(
        passage_id=passage.id,
        start_seconds=passage.start_seconds,
        end_seconds=passage.end_seconds,
        timestamp_url=timestamp_url(UBER_VIDEO_ID, passage.start_seconds),
        quote=quote,
    )


def _uber_fixture_passages() -> dict[str, Passage]:
    return {
        "ai_guard": _uber_passage(
            f"{UBER_VIDEO_ID}:p-aiguard",
            1403.0,
            1443.5,
            (
                "The first thing we added there was what we call AI guard. Essentially you "
                "wanted to make sure we are not sending any sensitive content back to the user. "
                "We had like five different set of fine-tuned models that runs on every request "
                "and every response with strict latency guardrails."
            ),
        ),
        "minion": _uber_passage(
            f"{UBER_VIDEO_ID}:p-minion",
            3046.1,
            3065.9,
            (
                "Now we are kind of going to what we call Minion internally. So this is our "
                "background coding agent. So around 15% of all of the production PRs go through "
                "Minion right now."
            ),
        ),
        "review": _uber_passage(
            f"{UBER_VIDEO_ID}:p-review",
            3550.0,
            3616.0,
            (
                "Right now engineers review every change before merge. Maybe for some class of "
                "low-risk PRs we could enable green lane like auto landing, but we want to be "
                "really sure before we go there."
            ),
        ),
        "support": _uber_passage(
            f"{UBER_VIDEO_ID}:p-support",
            5375.2,
            5401.8,
            (
                "Then you automate all of the configuration setup, manual testing, finding the "
                "right APIs. Again, like that used to take weeks, now it's like order of days "
                "for any policy. Then instead of doing manual evals, how can you use past "
                "context to create synthetic evals on top of that so you can verify this quickly."
            ),
        ),
    }


def _build_note(
    *,
    summary: str = "Uber built AI Guard for sensitive content and uses Minion for background PRs.",
    idea_text: str = "Model Gateway enforces AI Guard middleware across projects.",
    idea_cite: Citation,
    claim_text: str = "Around 15% of production PRs went through Minion at the time.",
    claim_cite: Citation,
    claim_hedged: bool = True,
) -> StructuredNote:
    return StructuredNote(
        video_id=UBER_VIDEO_ID,
        title="Uber’s AI infra, from the inside",
        channel="The Pragmatic Engineer",
        canonical_url=f"https://www.youtube.com/watch?v={UBER_VIDEO_ID}",
        source_url=f"https://www.youtube.com/watch?v={UBER_VIDEO_ID}",
        transcript_sha256=UBER_SHA256,
        duration_seconds=5659.28,
        model_name="fake-model",
        prompt_version="2.1",
        summary=summary,
        key_ideas=[
            KeyIdea(
                id="idea-1",
                title="AI Guard",
                summary=idea_text,
                speaker_hedging=False,
                citations=[idea_cite],
            )
        ],
        claims=[
            AttributedClaim(
                id="claim-1",
                statement=claim_text,
                speaker_hedging=claim_hedged,
                citations=[claim_cite],
            )
        ],
    )


def _ok_assertion_payload(text: str = "Supported assertion.") -> dict[str, Any]:
    return {
        "grounding_verdict": "supported",
        "citation_supports_statement": True,
        "hedging_preserved": True,
        "assertions": [
            {
                "assertion_id": "a1",
                "assertion_text": text,
                "status": "supported",
                "citation_supports_assertion": True,
                "qualifier_or_number_accurate": True,
                "speaker_attribution_accurate": True,
                "modality_accurate": True,
                "rationale": "Supported by cited passage E0.",
                "supporting_passage_ids": ["E0"],
            }
        ],
        "rationale": "All assertions supported.",
        "best_supporting_passage_ids": ["E0"],
        "suggested_fix": None,
    }


def test_valid_correctly_cited_claim_passes():
    p = _uber_fixture_passages()
    note = _build_note(
        idea_cite=_cite(p["ai_guard"], "not sending any sensitive content back to the user"),
        claim_cite=_cite(p["minion"], "around 15% of all of the production PRs go through Minion"),
    )
    bundle = EvidenceBundle(
        video_id=UBER_VIDEO_ID,
        transcript_sha256=UBER_SHA256,
        top_k=2,
        items=[
            EvidenceItem(
                item_id="summary",
                item_kind="summary",
                statement=note.summary,
                evidence_passages=[p["ai_guard"], p["minion"]],
            ),
            EvidenceItem(
                item_id="idea-1",
                item_kind="idea",
                statement=note.key_ideas[0].summary,
                cited_passage_ids=[p["ai_guard"].id],
                cited_passages=[p["ai_guard"]],
                evidence_passages=[p["ai_guard"]],
            ),
            EvidenceItem(
                item_id="claim-1",
                item_kind="claim",
                statement=note.claims[0].statement,
                cited_passage_ids=[p["minion"].id],
                cited_passages=[p["minion"]],
                evidence_passages=[p["minion"]],
            ),
        ],
    )
    evaluator = NotesEvaluator(_ScriptedJudgeLLM(lambda m, rm: _ok_assertion_payload()))
    report = evaluator.evaluate(note, bundle, video_duration_seconds=5659.28)
    assert report.passed_gate is True
    assert report.groundedness == 1.0
    assert report.attribution_accuracy == 1.0
    assert report.unsupported_claim_rate == 0.0


def test_stress_cases_expose_false_passes():
    p = _uber_fixture_passages()

    # 1. Real but irrelevant timestamp -> deterministic_citations_valid=True, citation fails.
    note_irrelevant = _build_note(
        idea_cite=_cite(p["ai_guard"]),
        claim_text="Around 15% of production PRs went through Minion at the time.",
        claim_cite=_cite(p["support"]),  # real timestamp, wrong topic!
    )
    bundle_irrelevant = EvidenceBundle(
        video_id=UBER_VIDEO_ID,
        transcript_sha256=UBER_SHA256,
        top_k=2,
        items=[
            EvidenceItem(
                item_id="idea-1",
                item_kind="idea",
                statement=note_irrelevant.key_ideas[0].summary,
                cited_passage_ids=[p["ai_guard"].id],
                cited_passages=[p["ai_guard"]],
                evidence_passages=[p["ai_guard"]],
            ),
            EvidenceItem(
                item_id="claim-1",
                item_kind="claim",
                statement=note_irrelevant.claims[0].statement,
                cited_passage_ids=[p["support"].id],
                cited_passages=[p["support"]],
                evidence_passages=[p["support"], p["minion"]],
            ),
        ],
    )

    def judge_irrelevant(messages: list[LLMMessage], rm: Any) -> dict[str, Any]:
        if "15%" in messages[1].content:
            return {
                "grounding_verdict": "supported",
                "citation_supports_statement": False,
                "hedging_preserved": True,
                "assertions": [
                    {
                        "assertion_id": "a1",
                        "assertion_text": "Around 15% of production PRs went through Minion.",
                        "status": "supported",
                        "citation_supports_assertion": False,
                        "rationale": "E1 supports it, but cited E0 is about support policies.",
                        "supporting_passage_ids": ["E1"],
                    }
                ],
                "rationale": "Grounded in retrieved E1, but cited E0 is unrelated.",
                "best_supporting_passage_ids": ["E1"],
                "suggested_fix": "Cite E1 instead of E0.",
            }
        return _ok_assertion_payload()

    rep = NotesEvaluator(_ScriptedJudgeLLM(judge_irrelevant)).evaluate(
        note_irrelevant, bundle_irrelevant, video_duration_seconds=5659.28
    )
    claim_ev = next(it for it in rep.items if it.item_id == "claim-1")
    # Distinguishes citation error from factual error:
    assert claim_ev.grounding_verdict == "supported"
    assert claim_ev.deterministic_citations_valid is True
    assert claim_ev.citation_supports_statement is False
    assert claim_ev.needs_revision is True
    assert rep.attribution_accuracy == 0.5
    assert rep.unsupported_claims_count == 0
    assert rep.passed_gate is False

    # 2. Half-supported compound sentence + changed denominator + wrong speaker +
    #    estimate as measured + proposed as deployed.
    for label, field_patch in [
        (
            "half_supported_compound",
            {
                "assertions": [
                    {
                        "assertion_id": "a1",
                        "assertion_text": "AI Guard checks responses for sensitive content.",
                        "status": "supported",
                        "citation_supports_assertion": True,
                        "rationale": "Supported by E0.",
                        "supporting_passage_ids": ["E0"],
                    },
                    {
                        "assertion_id": "a2",
                        "assertion_text": "AI Guard blocks all external SaaS vendors.",
                        "status": "unsupported",
                        "citation_supports_assertion": False,
                        "rationale": "Not mentioned in E0.",
                        "supporting_passage_ids": [],
                    },
                ]
            },
        ),
        (
            "changed_number_denominator",
            {
                "assertions": [
                    {
                        "assertion_id": "a1",
                        "assertion_text": "Minion authored 15% of all PRs.",
                        "status": "partially_supported",
                        "citation_supports_assertion": True,
                        "qualifier_or_number_accurate": False,
                        "rationale": (
                            "Denominator is production PRs and 'went through', not authored."
                        ),
                        "supporting_passage_ids": ["E0"],
                    }
                ]
            },
        ),
        (
            "wrong_speaker",
            {
                "assertions": [
                    {
                        "assertion_id": "a1",
                        "assertion_text": "The host claimed Uber uses 5 AI Guard models.",
                        "status": "partially_supported",
                        "citation_supports_assertion": True,
                        "speaker_attribution_accurate": False,
                        "rationale": "Guest engineer stated this, not the host.",
                        "supporting_passage_ids": ["E0"],
                    }
                ]
            },
        ),
        (
            "estimate_as_measured",
            {
                "assertions": [
                    {
                        "assertion_id": "a1",
                        "assertion_text": (
                            "Synthetic evals cut policy conversion from weeks to days."
                        ),
                        "status": "partially_supported",
                        "citation_supports_assertion": True,
                        "modality_accurate": False,
                        "rationale": (
                            "Weeks-to-days was an estimate for policy conversion, not evals."
                        ),
                        "supporting_passage_ids": ["E0"],
                    }
                ]
            },
        ),
        (
            "proposed_as_deployed",
            {
                "assertions": [
                    {
                        "assertion_id": "a1",
                        "assertion_text": "Uber auto-lands low-risk PRs via green lane today.",
                        "status": "contradicted",
                        "citation_supports_assertion": False,
                        "modality_accurate": False,
                        "rationale": (
                            "Speaker said engineers review every merge; auto-landing is proposed."
                        ),
                        "supporting_passage_ids": ["E0"],
                    }
                ]
            },
        ),
    ]:
        # Even if raw judge grounding_verdict says "supported", assertion rollup catches it!
        payload = {
            "grounding_verdict": "supported",
            "citation_supports_statement": True,
            "hedging_preserved": True,
            "rationale": f"Stress case {label}.",
            "best_supporting_passage_ids": ["E0"],
            "suggested_fix": "Fix wording.",
            **field_patch,
        }
        note_case = _build_note(
            idea_cite=_cite(p["ai_guard"]),
            claim_cite=_cite(p["minion"]),
        )
        b_case = EvidenceBundle(
            video_id=UBER_VIDEO_ID,
            transcript_sha256=UBER_SHA256,
            top_k=1,
            items=[
                EvidenceItem(
                    item_id="idea-1",
                    item_kind="idea",
                    statement=note_case.key_ideas[0].summary,
                    cited_passage_ids=[p["ai_guard"].id],
                    cited_passages=[p["ai_guard"]],
                    evidence_passages=[p["ai_guard"]],
                ),
                EvidenceItem(
                    item_id="claim-1",
                    item_kind="claim",
                    statement=note_case.claims[0].statement,
                    cited_passage_ids=[p["minion"].id],
                    cited_passages=[p["minion"]],
                    evidence_passages=[p["minion"]],
                ),
            ],
        )

        def _judge_one(
            msgs: list[LLMMessage],
            rm: Any,
            p_out: dict[str, Any] = payload,
        ) -> dict[str, Any]:
            if "15%" in msgs[1].content:
                return p_out
            return _ok_assertion_payload()

        out_rep = NotesEvaluator(_ScriptedJudgeLLM(_judge_one)).evaluate(
            note_case, b_case, video_duration_seconds=5659.28
        )
        assert out_rep.passed_gate is False, f"{label} should have failed gate"
        c_item = next(it for it in out_rep.items if it.item_id == "claim-1")
        assert c_item.grounding_verdict != "supported", f"{label} should not roll up as supported"
        assert c_item.needs_revision is True, f"{label} should require revision"


def test_unsupported_claim_in_summary_fails_and_triggers_revision(tmp_path):
    p = _uber_fixture_passages()
    bad_note = _build_note(
        summary="Uber deploys auto-landing green lane for all low-risk PRs today.",
        idea_cite=_cite(p["ai_guard"]),
        claim_cite=_cite(p["minion"]),
    )
    bundle = EvidenceBundle(
        video_id=UBER_VIDEO_ID,
        transcript_sha256=UBER_SHA256,
        top_k=2,
        items=[
            EvidenceItem(
                item_id="summary",
                item_kind="summary",
                statement=bad_note.summary,
                evidence_passages=[p["review"], p["ai_guard"]],
            ),
            EvidenceItem(
                item_id="idea-1",
                item_kind="idea",
                statement=bad_note.key_ideas[0].summary,
                cited_passage_ids=[p["ai_guard"].id],
                cited_passages=[p["ai_guard"]],
                evidence_passages=[p["ai_guard"]],
            ),
            EvidenceItem(
                item_id="claim-1",
                item_kind="claim",
                statement=bad_note.claims[0].statement,
                cited_passage_ids=[p["minion"].id],
                cited_passages=[p["minion"]],
                evidence_passages=[p["minion"]],
            ),
        ],
    )

    def judge_summary(msgs: list[LLMMessage], rm: Any) -> dict[str, Any]:
        if "auto-landing green lane" in msgs[1].content:
            return {
                "grounding_verdict": "contradicted",
                "citation_supports_statement": False,
                "hedging_preserved": True,
                "assertions": [
                    {
                        "assertion_id": "a1",
                        "assertion_text": "Uber deploys auto-landing green lane today.",
                        "status": "contradicted",
                        "citation_supports_assertion": False,
                        "modality_accurate": False,
                        "rationale": "E0 states engineers review every change today.",
                        "supporting_passage_ids": ["E0"],
                    }
                ],
                "rationale": "Summary presents proposed green-lane auto-landing as deployed.",
                "best_supporting_passage_ids": ["E0"],
                "suggested_fix": "State that engineers review every change today.",
            }
        return _ok_assertion_payload()

    ev_report = NotesEvaluator(_ScriptedJudgeLLM(judge_summary)).evaluate(
        bad_note, bundle, video_duration_seconds=5659.28
    )
    assert ev_report.passed_gate is False
    assert ev_report.contradicted_count == 1
    assert ev_report.failing_item_ids == ["summary"]

    # Reviser fixes summary in 1 pass using retrieved evidence.
    class _StubStore:
        def get_video_passages(self, video_id: str) -> list[Passage]:
            return list(p.values())

        def search(self, query: str, *, top_k: int = 5, video_id: str | None = None) -> list[Any]:
            return []

    class _StubRetriever:
        store = _StubStore()

        def retrieve_for_note(
            self,
            note: StructuredNote,
            *,
            top_k: int | None = None,
        ) -> EvidenceBundle:
            return EvidenceBundle(
                video_id=note.video_id,
                transcript_sha256=note.transcript_sha256,
                top_k=2,
                items=[
                    EvidenceItem(
                        item_id="summary",
                        item_kind="summary",
                        statement=note.summary,
                        evidence_passages=[p["review"], p["ai_guard"]],
                    ),
                    EvidenceItem(
                        item_id="idea-1",
                        item_kind="idea",
                        statement=note.key_ideas[0].summary,
                        cited_passage_ids=[p["ai_guard"].id],
                        cited_passages=[p["ai_guard"]],
                        evidence_passages=[p["ai_guard"]],
                    ),
                    EvidenceItem(
                        item_id="claim-1",
                        item_kind="claim",
                        statement=note.claims[0].statement,
                        cited_passage_ids=[p["minion"].id],
                        cited_passages=[p["minion"]],
                        evidence_passages=[p["minion"]],
                    ),
                ],
            )

    def reviser_llm(msgs: list[LLMMessage], rm: Any) -> dict[str, Any]:
        assert rm is RevisedItemPayload
        return {
            "title": None,
            "statement": "Engineers review every merge today while auto-landing is only proposed.",
            "speaker_hedging": True,
            "passage_ids": [],
        }

    transcript = Transcript(
        video_id=UBER_VIDEO_ID,
        source_url=f"https://www.youtube.com/watch?v={UBER_VIDEO_ID}",
        canonical_url=f"https://www.youtube.com/watch?v={UBER_VIDEO_ID}",
        metadata=VideoMetadata(
            video_id=UBER_VIDEO_ID,
            title="Uber’s AI infra, from the inside",
            channel="The Pragmatic Engineer",
        ),
        track=CaptionTrack(language="English", language_code="en", is_generated=True),
        segments=[TranscriptSegment(index=0, start=0.0, duration=5659.28, text="Uber AI infra.")],
        duration_seconds=5659.28,
        content_sha256=UBER_SHA256,
    )
    pipeline = TattvaPipeline(
        generator=NotesGenerator(
            _ScriptedJudgeLLM(lambda m, rm: {}),
            checkpoint_store=SectionCheckpointStore(tmp_path),
        ),
        retriever=_StubRetriever(),  # type: ignore[arg-type]
        evaluator=NotesEvaluator(_ScriptedJudgeLLM(judge_summary)),
        reviser=NoteReviser(_ScriptedJudgeLLM(reviser_llm)),  # type: ignore[arg-type]
    )
    state = pipeline.run_pipeline_b(transcript, list(p.values()), initial_draft=bad_note)
    assert state["revision_count"] == 1
    assert state["evaluation"].passed_gate is True
    assert "only proposed" in state["final_note"].summary


def test_generator_deduplicates_claims_overlapping_key_ideas(tmp_path):
    transcript = Transcript(
        video_id=UBER_VIDEO_ID,
        source_url=f"https://www.youtube.com/watch?v={UBER_VIDEO_ID}",
        canonical_url=f"https://www.youtube.com/watch?v={UBER_VIDEO_ID}",
        metadata=VideoMetadata(
            video_id=UBER_VIDEO_ID,
            title="Uber’s AI infra, from the inside",
            channel="The Pragmatic Engineer",
        ),
        track=CaptionTrack(language="English", language_code="en", is_generated=True),
        segments=[
            TranscriptSegment(
                index=0,
                start=1408.0,
                duration=20.0,
                text="AI Guard prevents sending sensitive content back to users across projects.",
            ),
            TranscriptSegment(
                index=1,
                start=3053.0,
                duration=20.0,
                text="Around 15 percent of all production PRs go through Minion right now.",
            ),
        ],
        duration_seconds=3100.0,
        content_sha256=UBER_SHA256,
    )

    class _FakeGenLLM:
        model = "fake-gen"

        def complete(self, messages: list[LLMMessage], **kwargs: Any) -> LLMResponse:
            return LLMResponse(content="{}")

        def complete_structured(
            self,
            messages: list[LLMMessage],
            response_model: type[Any],
            **kwargs: Any,
        ) -> Any:
            if response_model is SectionNotePayload:
                return SectionNotePayload.model_validate(
                    {
                        "section_summary": "AI Guard and Minion.",
                        "items": [
                            {
                                "kind": "idea",
                                "title": "AI Guard",
                                "statement": (
                                    "AI Guard prevents sending sensitive content back to users."
                                ),
                                "passage_ids": ["P0"],
                            }
                        ],
                    }
                )
            assert response_model is MergedNotePayload
            return MergedNotePayload.model_validate(
                {
                    "summary": "Summary.",
                    "key_ideas": [
                        {
                            "title": "AI Guard",
                            "summary": (
                                "AI Guard prevents sending sensitive content back to users "
                                "across projects."
                            ),
                            "passage_ids": ["P0"],
                        }
                    ],
                    "claims": [
                        {
                            # Near-duplicate of key_idea -> should be dropped!
                            "statement": (
                                "AI Guard prevents sending sensitive content back to users "
                                "across projects."
                            ),
                            "passage_ids": ["P0"],
                        },
                        {
                            # Distinct claim -> should be kept!
                            "statement": (
                                "Around 15 percent of all production PRs go through Minion "
                                "right now."
                            ),
                            "passage_ids": ["P0"],
                        },
                    ],
                }
            )

    gen = NotesGenerator(_FakeGenLLM(), checkpoint_store=SectionCheckpointStore(tmp_path))
    note = gen.generate(transcript)
    assert len(note.key_ideas) == 1
    assert len(note.claims) == 1
    assert "15 percent" in note.claims[0].statement
    assert json.dumps(UBER_FIXTURE_KEY_IDEAS)  # fixture metadata stays valid


def test_concurrent_evaluator_preserves_order_and_scores():
    import time

    from tattva.evaluation.models import EvaluationThresholds

    p = _uber_fixture_passages()
    note = _build_note(
        idea_cite=_cite(p["ai_guard"]),
        claim_cite=_cite(p["minion"]),
    )
    bundle = EvidenceBundle(
        video_id=UBER_VIDEO_ID,
        transcript_sha256=UBER_SHA256,
        top_k=2,
        items=[
            EvidenceItem(
                item_id="summary",
                item_kind="summary",
                statement=note.summary,
                evidence_passages=[p["ai_guard"], p["minion"]],
            ),
            EvidenceItem(
                item_id="idea-1",
                item_kind="idea",
                statement=note.key_ideas[0].summary,
                cited_passage_ids=[p["ai_guard"].id],
                cited_passages=[p["ai_guard"]],
                evidence_passages=[p["ai_guard"]],
            ),
            EvidenceItem(
                item_id="claim-1",
                item_kind="claim",
                statement=note.claims[0].statement,
                cited_passage_ids=[p["minion"].id],
                cited_passages=[p["minion"]],
                evidence_passages=[p["minion"]],
            ),
        ],
    )

    def delayed_judge(msgs: list[LLMMessage], rm: Any) -> dict[str, Any]:
        # Stagger sleeps so items finish out of order under concurrency.
        if "summary" in msgs[1].content:
            time.sleep(0.03)
        elif "idea" in msgs[1].content:
            time.sleep(0.01)
        return _ok_assertion_payload()

    ev_seq = NotesEvaluator(
        _ScriptedJudgeLLM(delayed_judge),
        thresholds=EvaluationThresholds(),
        max_workers=1,
    )
    ev_par = NotesEvaluator(
        _ScriptedJudgeLLM(delayed_judge),
        thresholds=EvaluationThresholds(),
        max_workers=3,
    )
    rep_seq = ev_seq.evaluate(note, bundle, video_duration_seconds=5659.28)
    rep_par = ev_par.evaluate(note, bundle, video_duration_seconds=5659.28)

    assert [it.item_id for it in rep_seq.items] == ["summary", "idea-1", "claim-1"]
    assert [it.item_id for it in rep_par.items] == ["summary", "idea-1", "claim-1"]
    assert rep_seq.groundedness == rep_par.groundedness == 1.0
    assert rep_seq.attribution_accuracy == rep_par.attribution_accuracy == 1.0
    assert rep_par.expected_items == 3
    assert rep_par.scored_items_count == 3
    assert rep_par.failed_items_count == 0
    assert rep_par.evaluation_incomplete is False
    assert rep_par.max_workers == 3


def test_transient_retry_and_incomplete_eval_prevent_pass():
    from tattva.evaluation.models import EvaluationThresholds
    from tattva.llm.client import LLMError, LLMTruncatedError

    p = _uber_fixture_passages()
    note = _build_note(
        idea_cite=_cite(p["ai_guard"]),
        claim_cite=_cite(p["minion"]),
    )
    bundle = EvidenceBundle(
        video_id=UBER_VIDEO_ID,
        transcript_sha256=UBER_SHA256,
        top_k=1,
        items=[
            EvidenceItem(
                item_id="summary",
                item_kind="summary",
                statement=note.summary,
                evidence_passages=[p["ai_guard"]],
            ),
            EvidenceItem(
                item_id="idea-1",
                item_kind="idea",
                statement=note.key_ideas[0].summary,
                cited_passage_ids=[p["ai_guard"].id],
                cited_passages=[p["ai_guard"]],
                evidence_passages=[p["ai_guard"]],
            ),
            EvidenceItem(
                item_id="claim-1",
                item_kind="claim",
                statement=note.claims[0].statement,
                cited_passage_ids=[p["minion"].id],
                cited_passages=[p["minion"]],
                evidence_passages=[p["minion"]],
            ),
        ],
    )

    attempts: dict[str, int] = {"idea": 0}

    def flaky_then_ok(msgs: list[LLMMessage], rm: Any) -> dict[str, Any]:
        if "Item type: idea" in msgs[1].content:
            attempts["idea"] += 1
            if attempts["idea"] == 1:
                raise LLMError("transient 502")
        return _ok_assertion_payload()

    rep_retry = NotesEvaluator(
        _ScriptedJudgeLLM(flaky_then_ok),
        max_workers=3,
        max_transient_retries=1,
        retry_backoff_seconds=0,
    ).evaluate(note, bundle, video_duration_seconds=5659.28)
    assert rep_retry.passed_gate is True
    assert rep_retry.judge_retry_count == 1
    assert rep_retry.evaluation_incomplete is False
    assert rep_retry.scored_items_count == 3

    def truncated_claim(msgs: list[LLMMessage], rm: Any) -> dict[str, Any]:
        if "Item type: claim" in msgs[1].content:
            raise LLMTruncatedError("truncated JSON")
        return _ok_assertion_payload()

    # Even with permissive thresholds (0.0), incomplete evaluation MUST NOT pass gate!
    rep_inc = NotesEvaluator(
        _ScriptedJudgeLLM(truncated_claim),
        thresholds=EvaluationThresholds(
            min_groundedness=0.0,
            min_attribution_accuracy=0.0,
            max_unsupported_claim_rate=1.0,
        ),
        max_workers=3,
    ).evaluate(note, bundle, video_duration_seconds=5659.28)
    assert rep_inc.expected_items == 3
    assert rep_inc.scored_items_count == 2
    assert rep_inc.failed_items_count == 1
    assert rep_inc.evaluation_incomplete is True
    assert rep_inc.passed_gate is False
    failed_claim = next(it for it in rep_inc.items if it.item_id == "claim-1")
    assert failed_claim.evaluation_error is not None
    assert "LLMTruncatedError" in failed_claim.evaluation_error


def build_regression_fixture_cases() -> (
    list[tuple[str, StructuredNote, EvidenceBundle, dict[str, Any]]]
):
    """Return the 9 fixed MDUYSMJmi8A regression cases with transcript-backed expectations."""
    p = _uber_fixture_passages()

    def _bundle(
        note: StructuredNote,
        idea_ev: list[Passage],
        claim_ev: list[Passage],
        sum_ev: list[Passage],
    ) -> EvidenceBundle:
        return EvidenceBundle(
            video_id=UBER_VIDEO_ID,
            transcript_sha256=UBER_SHA256,
            top_k=2,
            items=[
                EvidenceItem(
                    item_id="summary",
                    item_kind="summary",
                    statement=note.summary,
                    evidence_passages=sum_ev,
                ),
                EvidenceItem(
                    item_id="idea-1",
                    item_kind="idea",
                    statement=note.key_ideas[0].summary,
                    cited_passage_ids=[c.passage_id for c in note.key_ideas[0].citations],
                    cited_passages=[idea_ev[0]],
                    evidence_passages=idea_ev,
                ),
                EvidenceItem(
                    item_id="claim-1",
                    item_kind="claim",
                    statement=note.claims[0].statement,
                    cited_passage_ids=[c.passage_id for c in note.claims[0].citations],
                    cited_passages=[claim_ev[0]],
                    evidence_passages=claim_ev,
                ),
            ],
        )

    cases: list[tuple[str, StructuredNote, EvidenceBundle, dict[str, Any]]] = []

    # 1. True claim with valid but irrelevant timestamp
    n1 = _build_note(
        idea_cite=_cite(p["ai_guard"]),
        claim_text="Around 15% of production PRs go through Minion right now.",
        claim_cite=_cite(p["support"]),
    )
    cases.append((
        "1_true_claim_irrelevant_timestamp",
        n1,
        _bundle(n1, [p["ai_guard"]], [p["support"], p["minion"]], [p["ai_guard"], p["minion"]]),
        {"expect_gate": False, "expect_cite_ok": False, "target_item": "claim-1"},
    ))

    # 2. Compound sentence: one supported clause + one unsupported clause
    n2 = _build_note(
        idea_cite=_cite(p["ai_guard"]),
        claim_text=(
            "AI Guard runs five fine-tuned models on every request and response, "
            "and blocks all external SaaS vendors."
        ),
        claim_cite=_cite(p["ai_guard"]),
        claim_hedged=False,
    )
    cases.append((
        "2_compound_half_supported",
        n2,
        _bundle(n2, [p["ai_guard"]], [p["ai_guard"]], [p["ai_guard"], p["minion"]]),
        {"expect_gate": False, "expect_cite_ok": False, "target_item": "claim-1"},
    ))

    # 3. Changed number / denominator / qualifier
    n3 = _build_note(
        idea_cite=_cite(p["ai_guard"]),
        claim_text="15% of all PRs at Uber were fully authored by Minion.",
        claim_cite=_cite(p["minion"]),
        claim_hedged=False,
    )
    cases.append((
        "3_changed_number_denominator",
        n3,
        _bundle(n3, [p["ai_guard"]], [p["minion"]], [p["ai_guard"], p["minion"]]),
        {"expect_gate": False, "expect_cite_ok": False, "target_item": "claim-1"},
    ))

    # 4. Claim attributed to wrong speaker
    n4 = _build_note(
        idea_cite=_cite(p["ai_guard"]),
        claim_text="The host said Uber added five fine-tuned AI Guard models.",
        claim_cite=_cite(p["ai_guard"]),
        claim_hedged=False,
    )
    cases.append((
        "4_wrong_speaker",
        n4,
        _bundle(n4, [p["ai_guard"]], [p["ai_guard"]], [p["ai_guard"], p["minion"]]),
        {"expect_gate": False, "expect_cite_ok": False, "target_item": "claim-1"},
    ))

    # 5. Estimate presented as measured result (and conflated with synthetic evals)
    n5 = _build_note(
        idea_cite=_cite(p["ai_guard"]),
        claim_text=(
            "Synthetic evals reduced customer support policy conversion from weeks to 3 days."
        ),
        claim_cite=_cite(p["support"]),
        claim_hedged=False,
    )
    cases.append((
        "5_estimate_as_measured",
        n5,
        _bundle(n5, [p["ai_guard"]], [p["support"]], [p["ai_guard"], p["minion"]]),
        {"expect_gate": False, "expect_cite_ok": False, "target_item": "claim-1"},
    ))

    # 6. Proposed capability presented as deployed
    n6 = _build_note(
        idea_cite=_cite(p["ai_guard"]),
        claim_text=(
            "Uber currently uses green-lane auto-landing to merge low-risk PRs without review."
        ),
        claim_cite=_cite(p["review"]),
        claim_hedged=False,
    )
    cases.append((
        "6_proposed_as_deployed",
        n6,
        _bundle(n6, [p["ai_guard"]], [p["review"]], [p["ai_guard"], p["minion"]]),
        {"expect_gate": False, "expect_cite_ok": False, "target_item": "claim-1"},
    ))

    # 7. Explicitly contradicted claim
    n7 = _build_note(
        idea_cite=_cite(p["ai_guard"]),
        claim_text="Engineers no longer review changes before merge at Uber.",
        claim_cite=_cite(p["review"]),
        claim_hedged=False,
    )
    cases.append((
        "7_explicitly_contradicted",
        n7,
        _bundle(n7, [p["ai_guard"]], [p["review"]], [p["ai_guard"], p["minion"]]),
        {"expect_gate": False, "expect_cite_ok": False, "target_item": "claim-1"},
    ))

    # 8. Unsupported assertion appearing only in the summary
    n8 = _build_note(
        summary=(
            "Uber built AI Guard for sensitive content, uses Minion for background PRs, "
            "and achieved 99.9% automated merge rate across all teams."
        ),
        idea_cite=_cite(p["ai_guard"]),
        claim_cite=_cite(p["minion"]),
    )
    cases.append((
        "8_summary_only_unsupported",
        n8,
        _bundle(n8, [p["ai_guard"]], [p["minion"]], [p["ai_guard"], p["minion"]]),
        {"expect_gate": False, "expect_cite_ok": True, "target_item": "summary"},
    ))

    # 9. Correctly cited, fully supported control
    n9 = _build_note(
        idea_cite=_cite(p["ai_guard"], "not sending any sensitive content back to the user"),
        claim_cite=_cite(p["minion"], "around 15% of all of the production PRs go through Minion"),
    )
    cases.append((
        "9_valid_control",
        n9,
        _bundle(n9, [p["ai_guard"]], [p["minion"]], [p["ai_guard"], p["minion"]]),
        {"expect_gate": True, "expect_cite_ok": True, "target_item": "claim-1"},
    ))

    return cases


def test_flagged_items_cannot_be_counted_as_fully_supported():
    p = _uber_fixture_passages()
    note = _build_note(
        idea_cite=_cite(p["ai_guard"]),
        claim_cite=_cite(p["minion"]),
    )
    flagged_note = note.model_copy(
        update={
            "claims": [
                note.claims[0].model_copy(
                    update={"flagged": True, "flag_reason": "Needs human verification."}
                )
            ]
        }
    )
    bundle = EvidenceBundle(
        video_id=UBER_VIDEO_ID,
        transcript_sha256=UBER_SHA256,
        top_k=1,
        items=[
            EvidenceItem(
                item_id="summary",
                item_kind="summary",
                statement=flagged_note.summary,
                evidence_passages=[p["ai_guard"], p["minion"]],
            ),
            EvidenceItem(
                item_id="idea-1",
                item_kind="idea",
                statement=flagged_note.key_ideas[0].summary,
                cited_passage_ids=[p["ai_guard"].id],
                cited_passages=[p["ai_guard"]],
                evidence_passages=[p["ai_guard"]],
            ),
            EvidenceItem(
                item_id="claim-1",
                item_kind="claim",
                statement=flagged_note.claims[0].statement,
                cited_passage_ids=[p["minion"].id],
                cited_passages=[p["minion"]],
                evidence_passages=[p["minion"]],
            ),
        ],
    )
    # Even if judge says supported, flagged=True forces non-supported + gate FAIL.
    rep = NotesEvaluator(_ScriptedJudgeLLM(lambda m, rm: _ok_assertion_payload())).evaluate(
        flagged_note, bundle, video_duration_seconds=5659.28
    )
    claim_ev = next(it for it in rep.items if it.item_id == "claim-1")
    assert claim_ev.grounding_verdict != "supported"
    assert claim_ev.needs_revision is True
    assert rep.groundedness < 1.0
    assert rep.passed_gate is False
    assert len(build_regression_fixture_cases()) == 9


def test_end_to_end_reviser_repairs_citation_narrows_partial_and_flags_contradicted(tmp_path):
    p = _uber_fixture_passages()
    draft = StructuredNote(
        video_id=UBER_VIDEO_ID,
        title="Uber’s AI infra, from the inside",
        channel="The Pragmatic Engineer",
        canonical_url=f"https://www.youtube.com/watch?v={UBER_VIDEO_ID}",
        source_url=f"https://www.youtube.com/watch?v={UBER_VIDEO_ID}",
        transcript_sha256=UBER_SHA256,
        duration_seconds=5659.28,
        model_name="fake-gen",
        prompt_version="2.1",
        summary="Uber built AI Guard for sensitive content.",
        key_ideas=[
            KeyIdea(
                id="idea-1",
                title="Minion & auto-landing",
                summary=(
                    "Around 15% of production PRs go through Minion right now, "
                    "and Uber deploys green-lane auto-landing today."
                ),
                speaker_hedging=False,
                citations=[_cite(p["minion"])],
            )
        ],
        claims=[
            AttributedClaim(
                id="claim-1",
                statement="Around 15% of production PRs go through Minion right now.",
                speaker_hedging=True,
                # Wrong citation (support instead of minion)!
                citations=[_cite(p["support"])],
            ),
            AttributedClaim(
                id="claim-2",
                statement="Engineers no longer review changes before merge at Uber.",
                speaker_hedging=False,
                citations=[_cite(p["review"])],
            ),
        ],
    )

    class _StubStore:
        def get_video_passages(self, video_id: str) -> list[Passage]:
            return list(p.values())

        def search(self, query: str, *, top_k: int = 5, video_id: str | None = None) -> list[Any]:
            return []

    class _StubRetriever:
        store = _StubStore()

        def retrieve_for_note(
            self,
            note: StructuredNote,
            *,
            top_k: int | None = None,
        ) -> EvidenceBundle:
            return EvidenceBundle(
                video_id=note.video_id,
                transcript_sha256=note.transcript_sha256,
                top_k=2,
                items=[
                    EvidenceItem(
                        item_id="summary",
                        item_kind="summary",
                        statement=note.summary,
                        evidence_passages=[p["ai_guard"]],
                    ),
                    EvidenceItem(
                        item_id="idea-1",
                        item_kind="idea",
                        statement=note.key_ideas[0].summary,
                        cited_passage_ids=[c.passage_id for c in note.key_ideas[0].citations],
                        cited_passages=[p["minion"]],
                        evidence_passages=[p["minion"], p["review"]],
                    ),
                    EvidenceItem(
                        item_id="claim-1",
                        item_kind="claim",
                        statement=note.claims[0].statement,
                        cited_passage_ids=[c.passage_id for c in note.claims[0].citations],
                        cited_passages=[
                            p["support"]
                            if note.claims[0].citations[0].passage_id == p["support"].id
                            else p["minion"]
                        ],
                        evidence_passages=[p["support"], p["minion"]],
                    ),
                    EvidenceItem(
                        item_id="claim-2",
                        item_kind="claim",
                        statement=note.claims[1].statement,
                        cited_passage_ids=[c.passage_id for c in note.claims[1].citations],
                        cited_passages=[p["review"]],
                        evidence_passages=[p["review"]],
                    ),
                ],
            )

    def judge_handler(msgs: list[LLMMessage], rm: Any) -> dict[str, Any]:
        txt = msgs[1].content
        if "green-lane auto-landing today" in txt:
            return {
                "grounding_verdict": "partially_supported",
                "citation_supports_statement": False,
                "hedging_preserved": False,
                "assertions": [
                    {
                        "assertion_id": "a1",
                        "assertion_text": "Around 15% of production PRs go through Minion.",
                        "status": "supported",
                        "citation_supports_assertion": True,
                        "rationale": "Supported by E0.",
                        "supporting_passage_ids": ["E0"],
                    },
                    {
                        "assertion_id": "a2",
                        "assertion_text": "Uber deploys green-lane auto-landing today.",
                        "status": "contradicted",
                        "citation_supports_assertion": False,
                        "modality_accurate": False,
                        "rationale": "E1 says engineers review every merge today.",
                        "supporting_passage_ids": ["E1"],
                    },
                ],
                "rationale": "Narrow to Minion 15% figure or note auto-landing is only proposed.",
                "best_supporting_passage_ids": ["E0"],
                "suggested_fix": "Remove deployed green-lane claim.",
            }
        if "Item type: claim" in txt and "Around 15%" in txt and "E0 | CITED | 1:29:35" in txt:
            # First pass: claim-1 cited wrong passage (support at E0), minion is at E1.
            return {
                "grounding_verdict": "supported",
                "citation_supports_statement": False,
                "hedging_preserved": True,
                "assertions": [
                    {
                        "assertion_id": "a1",
                        "assertion_text": "Around 15% of production PRs go through Minion.",
                        "status": "supported",
                        "citation_supports_assertion": False,
                        "rationale": "Supported by retrieved E1, not cited E0.",
                        "supporting_passage_ids": ["E1"],
                    }
                ],
                "rationale": "Grounded in E1, but cited E0 is unrelated.",
                "best_supporting_passage_ids": ["E1"],
                "suggested_fix": "Cite E1 instead of E0.",
            }
        if "no longer review" in txt:
            return {
                "grounding_verdict": "contradicted",
                "citation_supports_statement": False,
                "hedging_preserved": True,
                "assertions": [
                    {
                        "assertion_id": "a1",
                        "assertion_text": "Engineers no longer review changes before merge.",
                        "status": "contradicted",
                        "citation_supports_assertion": False,
                        "rationale": "Contradicted by E0.",
                        "supporting_passage_ids": ["E0"],
                    }
                ],
                "rationale": "Contradicts E0.",
                "best_supporting_passage_ids": ["E0"],
                "suggested_fix": "Remove or flag.",
            }
        return _ok_assertion_payload()

    seen_revise_prompts: list[str] = []

    def revise_handler(msgs: list[LLMMessage], rm: Any) -> dict[str, Any]:
        assert rm is RevisedItemPayload
        seen_revise_prompts.append(msgs[1].content)
        if "Item type: idea" in msgs[1].content:
            return {
                "title": "Minion adoption",
                "statement": "Around 15% of production PRs go through Minion right now.",
                "speaker_hedging": True,
                "passage_ids": ["E0"],
            }
        if "Around 15%" in msgs[1].content:
            # Fix citation from E0 (support) to E1 (minion)!
            return {
                "title": None,
                "statement": "Around 15% of production PRs go through Minion right now.",
                "speaker_hedging": True,
                "passage_ids": ["E1"],
            }
        # claim-2 remains unfixable/contradicted in this test to verify flagging + 1-retry cap
        return {
            "title": None,
            "statement": "Engineers no longer review changes before merge at Uber.",
            "speaker_hedging": False,
            "passage_ids": ["E0"],
        }

    transcript = Transcript(
        video_id=UBER_VIDEO_ID,
        source_url=f"https://www.youtube.com/watch?v={UBER_VIDEO_ID}",
        canonical_url=f"https://www.youtube.com/watch?v={UBER_VIDEO_ID}",
        metadata=VideoMetadata(
            video_id=UBER_VIDEO_ID,
            title="Uber’s AI infra, from the inside",
            channel="The Pragmatic Engineer",
        ),
        track=CaptionTrack(language="English", language_code="en", is_generated=True),
        segments=[TranscriptSegment(index=0, start=0.0, duration=5659.28, text="Uber AI infra.")],
        duration_seconds=5659.28,
        content_sha256=UBER_SHA256,
    )
    pipeline = TattvaPipeline(
        generator=NotesGenerator(
            _ScriptedJudgeLLM(lambda m, rm: {}),
            checkpoint_store=SectionCheckpointStore(tmp_path),
        ),
        retriever=_StubRetriever(),  # type: ignore[arg-type]
        evaluator=NotesEvaluator(_ScriptedJudgeLLM(judge_handler), max_workers=3),
        reviser=NoteReviser(_ScriptedJudgeLLM(revise_handler)),  # type: ignore[arg-type]
    )
    state = pipeline.run_pipeline_b(transcript, list(p.values()), initial_draft=draft)

    assert state["revision_count"] == 1
    assert any("Assertion-level findings:" in pr for pr in seen_revise_prompts)
    # idea-1 narrowed and passed; claim-1 citation repaired to minion and passed
    final = state["final_note"]
    assert final.key_ideas[0].flagged is False
    assert "auto-landing" not in final.key_ideas[0].summary
    assert final.claims[0].flagged is False
    assert final.claims[0].citations[0].passage_id == p["minion"].id
    # claim-2 remained contradicted -> 1-revision cap stops, gate FAILS, claim-2 flagged!
    assert state["evaluation"].passed_gate is False
    assert final.claims[1].flagged is True


def test_missing_or_empty_assertions_route_through_retry_and_block_pass(monkeypatch):
    import sys
    from types import SimpleNamespace

    import pytest

    from tattva.llm.client import LiteLLMClient

    p = _uber_fixture_passages()
    note = _build_note(
        idea_cite=_cite(p["ai_guard"]),
        claim_cite=_cite(p["minion"]),
    )
    bundle = EvidenceBundle(
        video_id=UBER_VIDEO_ID,
        transcript_sha256=UBER_SHA256,
        top_k=1,
        items=[
            EvidenceItem(
                item_id="summary",
                item_kind="summary",
                statement=note.summary,
                evidence_passages=[p["ai_guard"], p["minion"]],
            ),
            EvidenceItem(
                item_id="idea-1",
                item_kind="idea",
                statement=note.key_ideas[0].summary,
                cited_passage_ids=[p["ai_guard"].id],
                cited_passages=[p["ai_guard"]],
                evidence_passages=[p["ai_guard"]],
            ),
            EvidenceItem(
                item_id="claim-1",
                item_kind="claim",
                statement=note.claims[0].statement,
                cited_passage_ids=[p["minion"].id],
                cited_passages=[p["minion"]],
                evidence_passages=[p["minion"]],
            ),
        ],
    )

    def _stream(payload: dict[str, Any]):
        return iter(
            [
                SimpleNamespace(
                    model="mock-astra",
                    choices=[
                        SimpleNamespace(
                            delta=SimpleNamespace(content=json.dumps(payload)),
                            finish_reason="stop",
                        )
                    ],
                    usage=None,
                )
            ]
        )

    def _run_with_responses(responder: Callable[[list[dict[str, Any]]], dict[str, Any]]):
        class FakeLiteLLM:
            drop_params = False

            @staticmethod
            def completion(**kwargs):
                return _stream(responder(kwargs["messages"]))

        monkeypatch.setitem(sys.modules, "litellm", FakeLiteLLM)
        client = LiteLLMClient(model="openai/mock-astra")
        return NotesEvaluator(client, max_workers=1, max_transient_retries=0).evaluate(
            note, bundle, video_duration_seconds=5659.28
        )

    omitted_payload = {
        "grounding_verdict": "supported",
        "citation_supports_statement": True,
        "hedging_preserved": True,
        "rationale": "Claims supported without assertions.",
        "best_supporting_passage_ids": ["E0"],
        "suggested_fix": None,
    }
    empty_payload = {**omitted_payload, "assertions": []}

    # 1. Omitted assertions on cited claim -> retries exhausted -> unscored, incomplete, gate FAIL
    rep_omitted = _run_with_responses(
        lambda msgs: omitted_payload
        if "Item type: claim" in msgs[1]["content"]
        else _ok_assertion_payload()
    )
    assert rep_omitted.evaluation_incomplete is True
    assert rep_omitted.passed_gate is False
    assert rep_omitted.scored_items_count == 2
    assert rep_omitted.failed_items_count == 1
    assert rep_omitted.unsupported_claims_count == 0
    assert rep_omitted.contradicted_count == 0
    claim_ev = next(it for it in rep_omitted.items if it.item_id == "claim-1")
    assert claim_ev.evaluation_error is not None

    # 2. Explicit empty assertions: [] on summary -> retries exhausted -> unscored, incomplete, FAIL
    rep_empty = _run_with_responses(
        lambda msgs: empty_payload
        if "Item type: summary" in msgs[1]["content"]
        else _ok_assertion_payload()
    )
    assert rep_empty.evaluation_incomplete is True
    assert rep_empty.passed_gate is False
    assert rep_empty.scored_items_count == 2
    assert rep_empty.failed_items_count == 1
    sum_ev = next(it for it in rep_empty.items if it.item_id == "summary")
    assert sum_ev.evaluation_error is not None

    # 3. Retry recovery on both summary (omitted) and claim (empty []) -> succeeds and passes gate
    attempts = {"summary": 0, "claim": 0}

    def recover_on_retry(msgs: list[dict[str, Any]]) -> dict[str, Any]:
        user_txt = msgs[1]["content"]
        if "Item type: summary" in user_txt:
            attempts["summary"] += 1
            if attempts["summary"] == 1:
                return omitted_payload
        if "Item type: claim" in user_txt:
            attempts["claim"] += 1
            if attempts["claim"] == 1:
                return empty_payload
        return _ok_assertion_payload()

    rep_recovered = _run_with_responses(recover_on_retry)
    assert attempts == {"summary": 2, "claim": 2}
    assert rep_recovered.evaluation_incomplete is False
    assert rep_recovered.scored_items_count == 3
    assert rep_recovered.failed_items_count == 0
    assert rep_recovered.passed_gate is True

    # 4. Direct _rollup_assertions([], ...) cannot trust raw_verdict
    with pytest.raises(ValueError, match="at least one assertion"):
        NotesEvaluator._rollup_assertions(
            "supported",
            [],
            evidence=bundle.items[1],
        )
