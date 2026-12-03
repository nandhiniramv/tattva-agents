"""Adversarial & integration unit tests for Component 6 (LangGraph + A/B framework)."""

from __future__ import annotations

from typing import Any

import pytest
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

from conftest import EXAMPLE_ID, EXAMPLE_URL
from tattva.evaluation import EvidenceRetriever, NotesEvaluator
from tattva.gateway.models import CaptionTrack, Transcript, TranscriptSegment, VideoMetadata
from tattva.indexing import ChromaPassageStore, PassageIndexer
from tattva.llm.client import LLMError, LLMMessage, LLMResponse
from tattva.notes.checkpoints import SectionCheckpointStore
from tattva.notes.generator import NotesGenerator
from tattva.notes.models import MergedNotePayload, SectionNotePayload
from tattva.pipeline import (
    NoteReviser,
    RevisedItemPayload,
    TattvaPipeline,
    compare_evaluations,
    create_sqlite_checkpointer,
    render_ab_summary_markdown,
    run_ab_comparison,
)
from tattva.pipeline import cli as pipeline_cli


class _KeywordEmbedding(EmbeddingFunction[Documents]):
    KEYWORDS = ("token", "attention", "rag", "quantization")

    def __init__(self) -> None:
        pass

    def __call__(self, input: Documents) -> Embeddings:
        return [
            [float(t.lower().count(kw)) + 0.01 for kw in self.KEYWORDS]
            for t in input
        ]

    @staticmethod
    def name() -> str:
        return "tattva-pipeline-test-embedding"

    @staticmethod
    def build_from_config(config: dict) -> _KeywordEmbedding:
        return _KeywordEmbedding()

    def get_config(self) -> dict:
        return {}


class ScriptedLLM:
    def __init__(self, fn, model: str = "fake-model"):
        self.fn = fn
        self.model = model
        self.calls: list[str] = []

    def complete(self, messages, *, temperature=0.0, json_mode=False, max_tokens=None):
        return LLMResponse(content="{}", model=self.model)

    def complete_structured(
        self,
        messages: list[LLMMessage],
        response_model: type[Any],
        *,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        max_json_retries: int = 1,
    ):
        self.calls.append(response_model.__name__)
        return response_model.model_validate(self.fn(messages, response_model))


def _transcript() -> Transcript:
    return Transcript(
        video_id=EXAMPLE_ID,
        source_url=EXAMPLE_URL,
        metadata=VideoMetadata(video_id=EXAMPLE_ID, title="AI Talk", channel="Tech"),
        track=CaptionTrack(language_code="en", language="English", is_generated=False),
        segments=[
            TranscriptSegment(
                index=0,
                start=0.0,
                duration=25.0,
                text="RAG usually uses vector databases for semantic search.",
            ),
            TranscriptSegment(
                index=1,
                start=25.0,
                duration=25.0,
                text="Post-training quantization probably reduces weight memory by 75 percent.",
            ),
        ],
    )


def _setup_store(tmp_path) -> tuple[Transcript, ChromaPassageStore, list]:
    t = _transcript()
    store = ChromaPassageStore(tmp_path / "chroma", embedding_function=_KeywordEmbedding())
    passages = PassageIndexer(max_words=10, overlap_words=0).index(t, store)
    return t, store, passages


def _draft_handler(messages, response_model):
    if response_model is SectionNotePayload:
        return {
            "section_summary": "Covers RAG and quantization.",
            "items": [
                {
                    "kind": "idea",
                    "title": "RAG",
                    "statement": "RAG always requires vector databases.",
                    "speaker_hedging": False,
                    "passage_ids": ["P0"],
                },
                {
                    "kind": "claim",
                    "title": None,
                    "statement": (
                        "Post-training quantization probably reduces weight memory by 75%."
                    ),
                    "speaker_hedging": True,
                    "passage_ids": ["P1"],
                },
            ],
        }
    if response_model is MergedNotePayload:
        return {
            "summary": "Overview of RAG and quantization.",
            "key_ideas": [
                {
                    "title": "RAG",
                    "summary": "RAG always requires vector databases.",
                    "speaker_hedging": False,
                    "passage_ids": ["P0"],
                }
            ],
            "claims": [
                {
                    "statement": (
                        "Post-training quantization probably reduces weight memory by 75%."
                    ),
                    "speaker_hedging": True,
                    "passage_ids": ["P1"],
                }
            ],
        }
    raise AssertionError(f"Unexpected draft model {response_model}")


def test_pipeline_b_revises_once_and_passes_gate(tmp_path):
    t, store, passages = _setup_store(tmp_path)
    try:
        def gen_or_revise(messages, response_model):
            if response_model is RevisedItemPayload:
                return {
                    "title": "RAG",
                    "statement": "RAG usually uses vector databases for semantic search.",
                    "speaker_hedging": True,
                    "passage_ids": ["E0"],
                }
            return _draft_handler(messages, response_model)

        def judge(messages, response_model):
            user = messages[1].content
            if "always requires" in user:
                return {
                    "grounding_verdict": "partially_supported",
                    "citation_supports_statement": False,
                    "hedging_preserved": False,
                    "rationale": "Speaker said 'usually', not 'always requires'.",
                    "best_supporting_passage_ids": ["E0"],
                    "suggested_fix": "State that RAG usually uses vector databases.",
                }
            return {
                "grounding_verdict": "supported",
                "citation_supports_statement": True,
                "hedging_preserved": True,
                "rationale": "Directly supported by E0.",
                "best_supporting_passage_ids": ["E0"],
                "suggested_fix": None,
            }

        gen_llm = ScriptedLLM(gen_or_revise)
        judge_llm = ScriptedLLM(judge, model="fake-judge")
        checkpointer, conn = create_sqlite_checkpointer(tmp_path / "lg.sqlite")

        try:
            pipeline = TattvaPipeline(
                generator=NotesGenerator(
                    gen_llm, checkpoint_store=SectionCheckpointStore(tmp_path)
                ),
                retriever=EvidenceRetriever(store, top_k=2),
                evaluator=NotesEvaluator(judge_llm),
                reviser=NoteReviser(gen_llm),
                checkpointer=checkpointer,
            )

            _, state_b, ab = run_ab_comparison(pipeline, t, passages)
            assert state_b["revision_count"] == 1
            assert state_b["evaluation"].passed_gate is True
            assert state_b["final_note"].key_ideas[0].flagged is False
            assert "usually" in state_b["final_note"].key_ideas[0].summary
            assert "revise:idea-1" in state_b["audit_log"]
            assert (tmp_path / "lg.sqlite").is_file()
            # Valid claim-1 was NOT revised (only 1 RevisedItemPayload call)
            assert gen_llm.calls.count("RevisedItemPayload") == 1
            # Post-revision evaluation ONLY re-judged idea-1 (1 call), not untouched claim-1:
            # 2 calls in Baseline A + 2 in Pipeline B pass 1 + 1 in Pipeline B pass 2 = 5 total
            assert len(judge_llm.calls) == 5
            assert ab.fixed_item_ids == ["idea-1"]
            assert ab.regressed_item_ids == []
            assert ab.groundedness_delta == pytest.approx(0.5)
        finally:
            conn.close()
    finally:
        store.close()


def test_pipeline_b_enforces_max_one_retry_and_flags_uncertain(tmp_path):
    t, store, passages = _setup_store(tmp_path)
    try:
        revise_attempts = 0

        def gen_or_revise(messages, response_model):
            nonlocal revise_attempts
            if response_model is RevisedItemPayload:
                revise_attempts += 1
                # First return invalid alias E99 to also test repair retry, then E0
                ref = "E99" if revise_attempts == 1 else "E0"
                return {
                    "title": "RAG",
                    "statement": "Still uncertain statement.",
                    "speaker_hedging": False,
                    "passage_ids": [ref],
                }
            return _draft_handler(messages, response_model)

        def stubborn_judge(messages, response_model):
            return {
                "grounding_verdict": "unsupported",
                "citation_supports_statement": False,
                "hedging_preserved": False,
                "rationale": "Still unsupported after revision.",
                "best_supporting_passage_ids": [],
                "suggested_fix": "Verify manually.",
            }

        gen_llm = ScriptedLLM(gen_or_revise)
        pipeline = TattvaPipeline(
            generator=NotesGenerator(gen_llm, checkpoint_store=SectionCheckpointStore(tmp_path)),
            retriever=EvidenceRetriever(store, top_k=2),
            evaluator=NotesEvaluator(ScriptedLLM(stubborn_judge)),
            reviser=NoteReviser(gen_llm),
        )

        state_b = pipeline.run_pipeline_b(t, passages)
        # Strict 1-retry cap: never runs a second revision pass
        assert state_b["revision_count"] == 1
        assert state_b["evaluation"].passed_gate is False
        assert state_b["final_note"].key_ideas[0].flagged is True
        assert state_b["final_note"].claims[0].flagged is True
        assert "## ⚠️ Needs Verification" in state_b["published_markdown"]
    finally:
        store.close()


def test_ab_comparison_detects_regressions_and_renders_table(tmp_path):
    _, store, _ = _setup_store(tmp_path)
    store.close()
    from tattva.publishing import MarkdownPublisher
    from test_publishing import _sample_eval

    base = _sample_eval(passed=True)
    # Simulate a regression where idea-1 passed in A but failed in B
    ver = base.model_copy(
        update={
            "pipeline_mode": "pipeline_b",
            "groundedness": 0.5,
            "passed_gate": False,
            "failing_item_ids": ["idea-1"],
        }
    )
    ab = compare_evaluations(
        video_id=EXAMPLE_ID,
        title="Talk",
        transcript_sha256="a" * 64,
        generator_model="m1",
        baseline=base,
        verified=ver,
        revision_count=1,
        flagged_item_ids=["idea-1"],
    )
    assert ab.regressed_item_ids == ["idea-1"]
    assert ab.groundedness_delta == pytest.approx(-0.5)
    md = render_ab_summary_markdown([ab])
    assert "FLAGGED" in md
    assert MarkdownPublisher is not None


def test_tattva_run_cli_ab_mode_and_error_codes(tmp_path, monkeypatch):
    # 1. Bad transcript -> exit 2
    bad = tmp_path / "bad.json"
    bad.write_text("{bad", encoding="utf-8")
    assert pipeline_cli.main([str(bad)]) == 2

    t, store, _ = _setup_store(tmp_path)
    store.close()
    t_path = tmp_path / "transcript.json"
    t_path.write_text(t.model_dump_json(), encoding="utf-8")

    orig_store_cls = pipeline_cli.ChromaPassageStore
    monkeypatch.setattr(
        pipeline_cli,
        "ChromaPassageStore",
        lambda path, collection_name="tattva_passages": orig_store_cls(
            path, collection_name=collection_name, embedding_function=_KeywordEmbedding()
        ),
    )

    clean_llm = ScriptedLLM(
        lambda m, rm: (
            {
                "grounding_verdict": "supported",
                "citation_supports_statement": True,
                "hedging_preserved": True,
                "rationale": "Supported.",
                "best_supporting_passage_ids": ["E0"],
                "suggested_fix": None,
            }
            if rm.__name__ == "JudgeItemPayload"
            else _draft_handler(m, rm)
        )
    )
    class _ClientFactory:
        def __new__(cls, model=None):
            return clean_llm

        @classmethod
        def from_env(cls, role="generator"):
            return clean_llm

    monkeypatch.setattr(pipeline_cli, "LiteLLMClient", _ClientFactory)

    out_dir = tmp_path / "outputs"
    rc = pipeline_cli.main(
        [
            str(t_path),
            "--mode",
            "ab",
            "--chroma-dir",
            str(tmp_path / "chroma"),
            "--checkpoint-dir",
            str(tmp_path / "ckpts"),
            "--out-dir",
            str(out_dir),
        ]
    )
    assert rc == 0
    assert (out_dir / f"{EXAMPLE_ID}.baseline_a.md").is_file()
    assert (out_dir / f"{EXAMPLE_ID}.verified.md").is_file()
    assert (out_dir / f"{EXAMPLE_ID}.ab_report.json").is_file()
    assert (out_dir / f"{EXAMPLE_ID}.ab_summary.md").is_file()
    verified = (out_dir / f"{EXAMPLE_ID}.verified.eval.json").read_text(encoding="utf-8")
    assert '"passed_gate": true' in verified

    # 2. LLM failure -> exit 3
    def boom(*a, **kw):
        raise LLMError("llm down")

    failing_llm = ScriptedLLM(boom)
    class _FailingFactory:
        def __new__(cls, model=None):
            return failing_llm

        @classmethod
        def from_env(cls, role="generator"):
            return failing_llm

    monkeypatch.setattr(pipeline_cli, "LiteLLMClient", _FailingFactory)
    assert (
        pipeline_cli.main(
            [
                str(t_path),
                "--mode",
                "verified",
                "--chroma-dir",
                str(tmp_path / "chroma"),
                "--checkpoint-dir",
                str(tmp_path / "ckpts2"),
                "--out-dir",
                str(out_dir),
            ]
        )
        == 3
    )
