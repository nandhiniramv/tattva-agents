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
from tattva.pipeline.graph import build_thread_id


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


def _revising_gen(messages, response_model):
    if response_model is RevisedItemPayload:
        return {
            "title": "RAG",
            "statement": "RAG usually uses vector databases for semantic search.",
            "speaker_hedging": True,
            "passage_ids": ["E0"],
        }
    return _draft_handler(messages, response_model)

def _always_vs_usually_judge(messages, response_model):
    user = messages[1].content
    if "always requires" in user:
        return {
            "grounding_verdict": "partially_supported",
            "citation_supports_statement": False,
            "hedging_preserved": False,
            "assertions": [
                {
                    "assertion_id": "a1",
                    "assertion_text": "RAG always requires vector databases.",
                    "status": "partially_supported",
                    "citation_supports_assertion": False,
                    "rationale": "Speaker said 'usually', not 'always requires'.",
                    "supporting_passage_ids": ["E0"],
                }
            ],
            "rationale": "Speaker said 'usually', not 'always requires'.",
            "best_supporting_passage_ids": ["E0"],
            "suggested_fix": "State that RAG usually uses vector databases.",
        }
    return {
        "grounding_verdict": "supported",
        "citation_supports_statement": True,
        "hedging_preserved": True,
        "assertions": [
            {
                "assertion_id": "a1",
                "assertion_text": "Statement.",
                "status": "supported",
                "citation_supports_assertion": True,
                "rationale": "Directly supported by E0.",
                "supporting_passage_ids": ["E0"],
            }
        ],
        "rationale": "Directly supported by E0.",
        "best_supporting_passage_ids": ["E0"],
        "suggested_fix": None,
    }



def test_pipeline_b_revises_once_and_passes_gate(tmp_path):
    t, store, passages = _setup_store(tmp_path)
    try:
        gen_or_revise = _revising_gen
        judge = _always_vs_usually_judge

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
            # Post-revision evaluation re-judged only idea-1 (1 call), not summary/claim-1:
            # 3 calls in Baseline A + 3 in Pipeline B pass 1 + 1 in Pipeline B pass 2 = 7 total
            assert len(judge_llm.calls) == 7
            assert ab.fixed_item_ids == ["idea-1"]
            assert ab.regressed_item_ids == []
            assert ab.groundedness_delta == pytest.approx(0.3333, abs=1e-4)
        finally:
            conn.close()
    finally:
        store.close()


def test_pipeline_b_rerun_on_same_checkpointer_starts_from_fresh_state(tmp_path):
    """Re-running a video must not inherit revision_count/evaluation from a prior run."""
    t, store, passages = _setup_store(tmp_path)
    checkpointer, conn = create_sqlite_checkpointer(tmp_path / "lg.sqlite")
    try:
        gen_llm = ScriptedLLM(_revising_gen)
        pipeline = TattvaPipeline(
            generator=NotesGenerator(gen_llm, checkpoint_store=SectionCheckpointStore(tmp_path)),
            retriever=EvidenceRetriever(store, top_k=2),
            evaluator=NotesEvaluator(ScriptedLLM(_always_vs_usually_judge, model="fake-judge")),
            reviser=NoteReviser(gen_llm),
            checkpointer=checkpointer,
        )
        draft = pipeline.run_baseline_a(t, passages)["draft"]

        first = pipeline.run_pipeline_b(t, passages, initial_draft=draft)
        second = pipeline.run_pipeline_b(t, passages, initial_draft=draft)

        assert first["thread_id"] != second["thread_id"]
        assert first["thread_id"].startswith(f"{t.video_id}:{t.content_sha256[:12]}:standard:")
        for state in (first, second):
            assert state["revision_count"] == 1
            assert state["evaluation"].passed_gate is True
            assert state["audit_log"].count("publish:done") == 1
            assert "revise:idea-1" in state["audit_log"]
            assert not any(entry.startswith("flag:") for entry in state["audit_log"])
    finally:
        conn.close()
        store.close()


def test_build_thread_id_slugs_models_and_includes_run_id():
    tid = build_thread_id(
        video_id="vid",
        transcript_sha256="abcdef1234567890",
        detail="concise",
        generator_model="anthropic/claude-sonnet-5-5",
        judge_model="anthropic/claude-opus-5-5",
        run_id="run1",
    )
    assert tid == (
        "vid:abcdef123456:concise:anthropic-claude-sonnet-5-5:anthropic-claude-opus-5-5:run1"
    )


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
                "assertions": [
                    {
                        "assertion_id": "a1",
                        "assertion_text": "Still uncertain statement.",
                        "status": "unsupported",
                        "citation_supports_assertion": False,
                        "rationale": "Still unsupported after revision.",
                        "supporting_passage_ids": [],
                    }
                ],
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
                "assertions": [
                    {
                        "assertion_id": "a1",
                        "assertion_text": "Statement.",
                        "status": "supported",
                        "citation_supports_assertion": True,
                        "rationale": "Supported.",
                        "supporting_passage_ids": ["E0"],
                    }
                ],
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
        def from_env(cls, role="generator", model=None):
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
            "--max-words",
            "10",
            "--overlap-words",
            "0",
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
        def from_env(cls, role="generator", model=None):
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
                "--max-words",
                "10",
                "--overlap-words",
                "0",
                "--checkpoint-dir",
                str(tmp_path / "ckpts2"),
                "--out-dir",
                str(out_dir),
            ]
        )
        == 3
    )


def test_prompt_detail_level_interactive_and_non_tty_defaults(monkeypatch):
    # Non-TTY defaults straight to standard without prompting.
    monkeypatch.setattr(pipeline_cli.sys.stdin, "isatty", lambda: False)
    monkeypatch.setattr(pipeline_cli.sys.stdout, "isatty", lambda: False)
    assert pipeline_cli._prompt_detail_level(5600.0) == "standard"

    # Interactive TTY accepts empty Enter -> standard, or explicit choice.
    monkeypatch.setattr(pipeline_cli.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(pipeline_cli.sys.stdout, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda _: "")
    assert pipeline_cli._prompt_detail_level(5600.0) == "standard"
    monkeypatch.setattr("builtins.input", lambda _: "detailed")
    assert pipeline_cli._prompt_detail_level(5600.0) == "detailed"
    monkeypatch.setattr("builtins.input", lambda _: "1")
    assert pipeline_cli._prompt_detail_level(5600.0) == "concise"


def test_ab_cli_exports_structured_notes_metadata_and_scores_coverage(tmp_path, monkeypatch):
    import json

    from tattva.evaluation import coverage_cli
    from tattva.evaluation.coverage import GoldenKeyIdea, KeyIdeaCoverageReport, VideoAnnotation
    from tattva.llm.client import LLMTruncatedError
    from tattva.notes.models import StructuredNote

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

    def _ok_or_cov(messages, response_model):
        if response_model.__name__ == "JudgeItemPayload":
            return {
                "grounding_verdict": "supported",
                "citation_supports_statement": True,
                "hedging_preserved": True,
                "assertions": [
                    {
                        "assertion_id": "a1",
                        "assertion_text": "Statement.",
                        "status": "supported",
                        "citation_supports_assertion": True,
                        "rationale": "Supported.",
                        "supporting_passage_ids": ["E0"],
                    }
                ],
                "rationale": "Supported.",
                "best_supporting_passage_ids": ["E0"],
                "suggested_fix": None,
            }
        if response_model.__name__ == "GoldenIdeaMatchPayload":
            return {
                "captured": True,
                "matched_item_id": "idea-1",
                "rationale": "Captured by idea-1.",
            }
        return _draft_handler(messages, response_model)

    mock_llm = ScriptedLLM(_ok_or_cov)

    class _ClientFactory:
        def __new__(cls, model=None):
            return mock_llm

        @classmethod
        def from_env(cls, role="generator", model=None):
            return mock_llm

    monkeypatch.setattr(pipeline_cli, "LiteLLMClient", _ClientFactory)
    monkeypatch.setattr(coverage_cli, "LiteLLMClient", _ClientFactory)

    out_std = tmp_path / "out_standard"
    rc = pipeline_cli.main(
        [
            str(t_path),
            "--mode",
            "ab",
            "--detail",
            "standard",
            "--judge-workers",
            "2",
            "--chroma-dir",
            str(tmp_path / "chroma"),
            "--max-words",
            "10",
            "--overlap-words",
            "0",
            "--checkpoint-dir",
            str(tmp_path / "ckpts"),
            "--langgraph-db",
            str(tmp_path / "lg_std.sqlite"),
            "--out-dir",
            str(out_std),
        ]
    )
    assert rc == 0

    note_a_path = out_std / f"{EXAMPLE_ID}.baseline_a.json"
    note_b_path = out_std / f"{EXAMPLE_ID}.verified.json"
    meta_path = out_std / f"{EXAMPLE_ID}.run_metadata.json"
    assert note_a_path.is_file()
    assert note_b_path.is_file()
    assert meta_path.is_file()

    note_a = StructuredNote.model_validate_json(note_a_path.read_text(encoding="utf-8"))
    note_b = StructuredNote.model_validate_json(note_b_path.read_text(encoding="utf-8"))
    assert note_a.video_id == note_b.video_id == EXAMPLE_ID
    assert note_a.transcript_sha256 == note_b.transcript_sha256 == t.content_sha256
    assert note_a.pipeline_mode == "baseline_a"
    assert note_b.pipeline_mode == "pipeline_b"

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    assert meta["detail"] == "standard"
    assert meta["incomplete"] is False
    assert meta["judge_settings"]["max_workers"] == 2
    assert "generator_prompt_version" in meta
    assert "judge_prompt_version" in meta

    # Score both exported StructuredNote JSONs through tattva-coverage score
    ann_path = tmp_path / "annotation.json"
    ann = VideoAnnotation(
        video_id=EXAMPLE_ID,
        canonical_url=t.canonical_url,
        duration_seconds=t.duration_seconds,
        key_ideas=[GoldenKeyIdea(id="gold-1", idea="RAG uses vector databases.")],
    )
    ann_path.write_text(ann.model_dump_json(indent=2), encoding="utf-8")

    cov_a_path = out_std / f"{EXAMPLE_ID}.baseline_a.coverage.json"
    cov_b_path = out_std / f"{EXAMPLE_ID}.verified.coverage.json"
    assert (
        coverage_cli.main(
            [
                "score",
                str(note_a_path),
                "--annotation",
                str(ann_path),
                "--format",
                "json",
                "--out",
                str(cov_a_path),
            ]
        )
        == 0
    )
    assert (
        coverage_cli.main(
            [
                "score",
                str(note_b_path),
                "--annotation",
                str(ann_path),
                "--format",
                "json",
                "--out",
                str(cov_b_path),
            ]
        )
        == 0
    )
    cov_a = KeyIdeaCoverageReport.model_validate_json(cov_a_path.read_text(encoding="utf-8"))
    cov_b = KeyIdeaCoverageReport.model_validate_json(cov_b_path.read_text(encoding="utf-8"))
    assert cov_a.pipeline_mode == "baseline_a"
    assert cov_b.pipeline_mode == "pipeline_b"
    assert cov_a.key_idea_coverage == 1.0
    assert cov_b.key_idea_coverage == 1.0

    # Incomplete evaluation stays clearly identifiable in saved eval and run_metadata
    def _incomplete_judge(messages, response_model):
        if response_model.__name__ == "JudgeItemPayload":
            raise LLMTruncatedError("truncated")
        if response_model.__name__ == "RevisedItemPayload":
            return {
                "title": "RAG",
                "statement": "RAG uses vector databases.",
                "speaker_hedging": False,
                "passage_ids": ["E0"],
            }
        return _draft_handler(messages, response_model)

    inc_llm = ScriptedLLM(_incomplete_judge)

    class _IncFactory:
        def __new__(cls, model=None):
            return inc_llm

        @classmethod
        def from_env(cls, role="generator", model=None):
            return inc_llm

    monkeypatch.setattr(pipeline_cli, "LiteLLMClient", _IncFactory)
    out_inc = tmp_path / "out_incomplete"
    rc_inc = pipeline_cli.main(
        [
            str(t_path),
            "--mode",
            "ab",
            "--detail",
            "concise",
            "--chroma-dir",
            str(tmp_path / "chroma"),
            "--max-words",
            "10",
            "--overlap-words",
            "0",
            "--checkpoint-dir",
            str(tmp_path / "ckpts_inc"),
            "--langgraph-db",
            str(tmp_path / "lg_inc.sqlite"),
            "--out-dir",
            str(out_inc),
        ]
    )
    assert rc_inc == 0
    inc_meta = json.loads((out_inc / f"{EXAMPLE_ID}.run_metadata.json").read_text(encoding="utf-8"))
    assert inc_meta["detail"] == "concise"
    assert inc_meta["incomplete"] is True
    assert inc_meta["arms"]["baseline_a"]["evaluation_incomplete"] is True
    assert inc_meta["arms"]["pipeline_b"]["passed_gate"] is False


def _scripted_factory(llm):
    class _Factory:
        def __new__(cls, model=None):
            return llm

        @classmethod
        def from_env(cls, role="generator", model=None):
            return llm

    return _Factory


def test_benchmark_cli_runs_ab_records_failures_and_writes_combined_table(
    tmp_path, monkeypatch
):
    import json

    from tattva.pipeline import benchmark_cli

    t = _transcript()
    tdir = tmp_path / "transcripts"
    tdir.mkdir()
    (tdir / f"{t.video_id}.json").write_text(t.model_dump_json(), encoding="utf-8")
    (tdir / "broken.json").write_text("{bad", encoding="utf-8")

    orig_store_cls = benchmark_cli.ChromaPassageStore
    monkeypatch.setattr(
        benchmark_cli,
        "ChromaPassageStore",
        lambda path: orig_store_cls(path, embedding_function=_KeywordEmbedding()),
    )

    def handler(messages, response_model):
        if response_model.__name__ == "JudgeItemPayload":
            return _always_vs_usually_judge(messages, response_model)
        return _revising_gen(messages, response_model)

    monkeypatch.setattr(benchmark_cli, "LiteLLMClient", _scripted_factory(ScriptedLLM(handler)))

    out_dir = tmp_path / "bench"
    rc = benchmark_cli.main(
        [str(tdir), "--out-dir", str(out_dir), "--max-words", "10", "--overlap-words", "0"]
    )

    assert rc == 1  # one transcript failed to load
    assert (out_dir / "chroma").is_dir()
    assert (out_dir / "langgraph.sqlite").is_file()
    for suffix in ("baseline_a.json", "verified.json", "ab_report.json", "run_metadata.json"):
        assert (out_dir / f"{t.video_id}.{suffix}").is_file()

    summary = json.loads((out_dir / "benchmark_summary.json").read_text(encoding="utf-8"))
    statuses = {r["video_id"]: r["status"] for r in summary["results"]}
    assert statuses == {t.video_id: "completed", "broken": "failed"}

    md = (out_dir / "benchmark_summary.md").read_text(encoding="utf-8")
    assert "Operational reliability: 50.0%" in md
    assert "Cross-video means" in md
    assert "| `broken` | failed | load_transcript |" in md

    meta = json.loads((out_dir / f"{t.video_id}.run_metadata.json").read_text(encoding="utf-8"))
    assert meta["status"] == "completed"
    assert meta["arms"]["pipeline_b"]["revision_count"] == 1
    assert meta["langgraph_thread_id"].endswith(meta["run_id"])
    assert "generator_reasoning_effort" in meta and "judge_reasoning_effort" in meta


def test_tattva_run_ab_keeps_baseline_when_pipeline_b_fails(tmp_path, monkeypatch):
    import json

    t = _transcript()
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

    def handler(messages, response_model):
        if response_model.__name__ == "JudgeItemPayload":
            return _always_vs_usually_judge(messages, response_model)
        if response_model is RevisedItemPayload:
            raise LLMError("reviser down")
        return _draft_handler(messages, response_model)

    monkeypatch.setattr(pipeline_cli, "LiteLLMClient", _scripted_factory(ScriptedLLM(handler)))

    out_dir = tmp_path / "out"
    rc = pipeline_cli.main(
        [
            str(t_path),
            "--mode",
            "ab",
            "--detail",
            "standard",
            "--chroma-dir",
            str(tmp_path / "chroma"),
            "--langgraph-db",
            str(tmp_path / "lg.sqlite"),
            "--checkpoint-dir",
            str(tmp_path / "ckpts"),
            "--max-words",
            "10",
            "--overlap-words",
            "0",
            "--out-dir",
            str(out_dir),
        ]
    )
    assert rc == 3
    assert (out_dir / f"{t.video_id}.baseline_a.json").is_file()
    assert (out_dir / f"{t.video_id}.baseline_a.eval.json").is_file()
    assert not (out_dir / f"{t.video_id}.verified.json").exists()
    meta = json.loads((out_dir / f"{t.video_id}.run_metadata.json").read_text(encoding="utf-8"))
    assert meta["status"] == "baseline_only"
    assert meta["error_stage"] == "pipeline_b"
    assert meta["incomplete"] is True
