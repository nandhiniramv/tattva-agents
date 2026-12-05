"""Offline unit tests for Component 5 (NotesEvaluator, citation checks, and tattva-eval CLI)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

from conftest import EXAMPLE_ID, fixed_client_factory
from tattva.evaluation import (
    EvaluationReport,
    EvaluationThresholds,
    EvidenceBundle,
    EvidenceItem,
    JudgeItemPayload,
    NotesEvaluator,
    check_citation,
)
from tattva.evaluation import cli as eval_cli
from tattva.gateway.models import CaptionTrack, Transcript, TranscriptSegment, VideoMetadata
from tattva.indexing import ChromaPassageStore, PassageIndexer
from tattva.indexing.models import Passage
from tattva.llm.client import LLMError, LLMMessage, LLMResponse
from tattva.notes.models import AttributedClaim, Citation, KeyIdea, StructuredNote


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
        return "tattva-eval-test-embedding"

    @staticmethod
    def build_from_config(config: dict) -> _KeywordEmbedding:
        return _KeywordEmbedding()

    def get_config(self) -> dict:
        return {}


class FakeJudgeClient:
    def __init__(
        self,
        handler: Callable[[list[LLMMessage]], dict[str, Any]],
        model: str = "openai/gpt-6.2-sol",
    ):
        self.handler = handler
        self.model = model
        self.calls: list[list[LLMMessage]] = []

    def complete(self, messages, *, temperature=0.0, json_mode=False, max_tokens=None):
        self.calls.append(messages)
        return LLMResponse(content="{}", model=self.model)

    def complete_structured(
        self,
        messages,
        response_model,
        *,
        temperature=0.0,
        max_tokens=None,
        max_json_retries=1,
    ):
        self.calls.append(messages)
        return response_model.model_validate(self.handler(messages))


def _passage(pid: str, start: float, end: float, text: str) -> Passage:
    return Passage(
        id=pid,
        video_id=EXAMPLE_ID,
        text=text,
        start_seconds=start,
        end_seconds=end,
        segment_start_index=0,
        segment_end_index=0,
        transcript_sha256="a" * 64,
        source_url=f"https://youtu.be/{EXAMPLE_ID}",
        timestamp_url=f"https://www.youtube.com/watch?v={EXAMPLE_ID}&t={int(start)}s",
    )


def _citation(pid: str, start: float, end: float, quote: str | None = None) -> Citation:
    return Citation(
        passage_id=pid,
        start_seconds=start,
        end_seconds=end,
        timestamp_url=f"https://www.youtube.com/watch?v={EXAMPLE_ID}&t={int(start)}s",
        quote=quote,
    )


# ------------------------------------------------------------ deterministic citation checks


def test_check_citation_valid_and_failure_modes():
    p0 = _passage("p0", 10.0, 40.0, "RAG retrieves relevant documents from a vector store.")
    by_id = {"p0": p0}

    ok = check_citation(
        _citation("p0", 12.0, 40.0, quote="retrieves relevant documents"),
        video_id=EXAMPLE_ID,
        passage_by_id=by_id,
        video_duration_seconds=120.0,
    )
    assert ok.deterministic_valid is True
    assert ok.issues == []

    # 1. Missing passage ID
    bad_pid = check_citation(
        _citation("missing-id", 12.0, 40.0, quote="anything"),
        video_id=EXAMPLE_ID,
        passage_by_id=by_id,
        video_duration_seconds=120.0,
    )
    assert bad_pid.deterministic_valid is False
    assert bad_pid.passage_exists is False

    # 2. Timestamp outside video duration
    bad_video_ts = check_citation(
        _citation("p0", 250.0, 260.0),
        video_id=EXAMPLE_ID,
        passage_by_id=by_id,
        video_duration_seconds=120.0,
    )
    assert bad_video_ts.deterministic_valid is False
    assert bad_video_ts.timestamp_in_video_range is False

    # 3. Timestamp outside cited passage span
    bad_span = check_citation(
        _citation("p0", 90.0, 95.0),
        video_id=EXAMPLE_ID,
        passage_by_id=by_id,
        video_duration_seconds=120.0,
    )
    assert bad_span.deterministic_valid is False
    assert bad_span.timestamp_matches_passage is False

    # 4. Wrong YouTube deep link URL
    bad_url = Citation(
        passage_id="p0",
        start_seconds=12.0,
        end_seconds=40.0,
        timestamp_url="https://www.youtube.com/watch?v=WRONGVIDEO1&t=12s",
    )
    res_url = check_citation(bad_url, video_id=EXAMPLE_ID, passage_by_id=by_id)
    assert res_url.deterministic_valid is False
    assert res_url.url_valid is False

    # 5. Fabricated quote
    bad_quote = check_citation(
        _citation("p0", 12.0, 40.0, quote="this quote was never spoken"),
        video_id=EXAMPLE_ID,
        passage_by_id=by_id,
    )
    assert bad_quote.deterministic_valid is False
    assert bad_quote.quote_verbatim is False


# ------------------------------------------------------------ evaluator integration


def _sample_note_and_bundle():
    p0 = _passage("p0", 0.0, 30.0, "RAG retrieves documents from a vector store.")
    p1 = _passage("p1", 30.0, 60.0, "Quantization probably cuts memory usage by up to 75 percent.")
    note = StructuredNote(
        video_id=EXAMPLE_ID,
        title="Sample Talk",
        channel="Channel",
        source_url=f"https://www.youtube.com/watch?v={EXAMPLE_ID}",
        transcript_sha256="a" * 64,
        summary="Covers RAG and quantization.",
        key_ideas=[
            KeyIdea(
                id="idea-1",
                title="RAG",
                summary="RAG retrieves documents from a vector store.",
                citations=[_citation("p0", 0.0, 30.0, "RAG retrieves documents")],
            )
        ],
        claims=[
            AttributedClaim(
                id="claim-1",
                statement="Quantization probably cuts memory usage by up to 75 percent.",
                speaker_hedging=True,
                citations=[_citation("p1", 30.0, 60.0, "probably cuts memory usage")],
            )
        ],
        model_name="openai/gpt-4o-mini",
        prompt_version="2.0",
    )
    bundle = EvidenceBundle(
        video_id=EXAMPLE_ID,
        transcript_sha256="a" * 64,
        top_k=2,
        items=[
            EvidenceItem(
                item_id="idea-1",
                item_kind="idea",
                statement="RAG: RAG retrieves documents from a vector store.",
                cited_passage_ids=["p0"],
                cited_passages=[p0],
                evidence_passages=[p0, p1],
                citation_in_top_k=True,
            ),
            EvidenceItem(
                item_id="claim-1",
                item_kind="claim",
                statement="Quantization probably cuts memory usage by up to 75 percent.",
                cited_passage_ids=["p1"],
                cited_passages=[p1],
                evidence_passages=[p1, p0],
                citation_in_top_k=True,
            ),
        ],
    )
    return note, bundle, [p0, p1]


def test_evaluator_passes_when_all_items_supported_and_citations_valid():
    note, bundle, passages = _sample_note_and_bundle()
    judge = FakeJudgeClient(
        lambda msgs: {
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
            "rationale": "Directly supported by [CITED] passage E0.",
            "best_supporting_passage_ids": ["E0"],
            "suggested_fix": None,
        }
    )

    evaluator = NotesEvaluator(judge, ragas_scorer=lambda n, b: {"idea-1": 1.0, "claim-1": 0.9})
    report = evaluator.evaluate(note, bundle, video_passages=passages, video_duration_seconds=60.0)

    assert isinstance(report, EvaluationReport)
    assert report.passed_gate is True
    assert report.groundedness == 1.0
    assert report.attribution_accuracy == 1.0
    assert report.unsupported_claim_rate == 0.0
    assert report.ragas_faithfulness == 0.95
    assert report.failing_item_ids == []
    assert report.items[0].best_supporting_passage_ids == ["p0"]
    assert report.items[1].best_supporting_passage_ids == ["p1"]
    # Judge prompt marks CITED vs RETRIEVED and never contains drafting prompt
    assert "[E0 | CITED |" in judge.calls[0][1].content
    assert "[E1 | RETRIEVED |" in judge.calls[0][1].content


def test_evaluator_catches_wrong_citation_and_unsupported_claim():
    p0 = _passage("p0", 0.0, 30.0, "Introduces neural networks.")
    p1 = _passage("p1", 30.0, 60.0, "Brutus is mentioned as an example of stop-token prediction.")
    note = StructuredNote(
        video_id=EXAMPLE_ID,
        title="Talk",
        source_url=f"https://www.youtube.com/watch?v={EXAMPLE_ID}",
        transcript_sha256="a" * 64,
        summary="Summary.",
        key_ideas=[
            KeyIdea(
                id="idea-1",
                title="Stop tokens",
                summary="Brutus is used as a stop-token prediction example.",
                # Wrongly cites p0 instead of p1
                citations=[_citation("p0", 0.0, 30.0)],
            )
        ],
        claims=[
            AttributedClaim(
                id="claim-1",
                statement="The model has 999 billion parameters.",
                # Invented passage ID
                citations=[_citation("invented-pid", 10.0, 20.0)],
            )
        ],
        model_name="openai/gpt-4o-mini",
        prompt_version="2.0",
    )
    bundle = EvidenceBundle(
        video_id=EXAMPLE_ID,
        transcript_sha256="a" * 64,
        top_k=2,
        items=[
            EvidenceItem(
                item_id="idea-1",
                item_kind="idea",
                statement="Stop tokens: Brutus is used as a stop-token prediction example.",
                cited_passage_ids=["p0"],
                cited_passages=[p0],
                evidence_passages=[p0, p1],
                citation_in_top_k=False,
            ),
            EvidenceItem(
                item_id="claim-1",
                item_kind="claim",
                statement="The model has 999 billion parameters.",
                cited_passage_ids=["invented-pid"],
                cited_passages=[],
                missing_cited_ids=["invented-pid"],
                evidence_passages=[p0],
                citation_in_top_k=False,
            ),
        ],
    )

    def handler(msgs):
        user_msg = msgs[1].content
        if "Brutus" in user_msg:
            return {
                "grounding_verdict": "supported",
                "citation_supports_statement": False,
                "hedging_preserved": True,
                "assertions": [
                    {
                        "assertion_id": "a1",
                        "assertion_text": "Brutus is used as a stop-token prediction example.",
                        "status": "supported",
                        "citation_supports_assertion": False,
                        "rationale": "Brutus is in E1 (RETRIEVED), not in E0 (CITED).",
                        "supporting_passage_ids": ["E1"],
                    }
                ],
                "rationale": "Brutus is in E1 (RETRIEVED), not in E0 (CITED).",
                "best_supporting_passage_ids": ["E1"],
                "suggested_fix": "Update citation to E1.",
            }
        # Even if judge mistakenly said citation_supports=True, missing cited passage forces False
        return {
            "grounding_verdict": "unsupported",
            "citation_supports_statement": True,
            "hedging_preserved": True,
            "assertions": [
                {
                    "assertion_id": "a1",
                    "assertion_text": "The model has 999 billion parameters.",
                    "status": "unsupported",
                    "citation_supports_assertion": False,
                    "rationale": "999 billion parameters is never mentioned.",
                    "supporting_passage_ids": [],
                }
            ],
            "rationale": "999 billion parameters is never mentioned.",
            "best_supporting_passage_ids": [],
            "suggested_fix": "Remove unsupported parameter claim.",
        }

    report = NotesEvaluator(
        FakeJudgeClient(handler),
        thresholds=EvaluationThresholds(min_groundedness=0.95),
    ).evaluate(note, bundle, video_passages=[p0, p1])

    assert report.passed_gate is False
    assert report.groundedness == 0.5  # 1 supported / 2 items
    assert report.attribution_accuracy == 0.0  # 0/2 valid & supporting citations
    assert report.unsupported_claim_rate == 1.0  # 1/1 unsupported claim
    assert report.failing_item_ids == ["idea-1", "claim-1"]
    assert report.items[0].best_supporting_passage_ids == ["p1"]
    assert report.items[0].needs_revision is True
    assert report.items[1].citation_supports_statement is False


def test_evaluator_handles_empty_evidence_and_mismatches():
    note, bundle, passages = _sample_note_and_bundle()
    bundle.items[1].evidence_passages = []
    bundle.items[1].cited_passages = []

    judge = FakeJudgeClient(
        lambda msgs: JudgeItemPayload(
            grounding_verdict="supported",
            citation_supports_statement=True,
            assertions=[
                {
                    "assertion_id": "a1",
                    "assertion_text": "Statement.",
                    "status": "supported",
                    "citation_supports_assertion": True,
                    "rationale": "Ok",
                    "supporting_passage_ids": ["E0"],
                }
            ],
            rationale="Ok",
            best_supporting_passage_ids=["E0"],
        ).model_dump()
    )
    report = NotesEvaluator(judge).evaluate(note, bundle, video_passages=passages)
    assert len(judge.calls) == 1  # claim-1 skipped LLM and became unsupported
    assert report.items[1].grounding_verdict == "unsupported"

    # Mismatched video_id raises ValueError
    bundle.video_id = "otherVid001"
    with pytest.raises(ValueError, match="does not match"):
        NotesEvaluator(judge).evaluate(note, bundle)


# ------------------------------------------------------------ CLI integration


def test_eval_cli_end_to_end_and_error_codes(tmp_path, monkeypatch, capsys):
    # 1. Bad note JSON -> exit 2
    bad_note = tmp_path / "bad.json"
    bad_note.write_text("{not json", encoding="utf-8")
    assert eval_cli.main([str(bad_note)]) == 2

    # 2. Index a tiny video into Chroma and run tattva-eval
    t = Transcript(
        video_id=EXAMPLE_ID,
        source_url=f"https://youtu.be/{EXAMPLE_ID}",
        metadata=VideoMetadata(video_id=EXAMPLE_ID, title="Test Video"),
        track=CaptionTrack(language_code="en", language="English", is_generated=False),
        segments=[
            TranscriptSegment(
                index=0,
                start=0.0,
                duration=20.0,
                text="RAG retrieves documents from Chroma vector store.",
            )
        ],
    )
    t_path = tmp_path / "transcript.json"
    t_path.write_text(t.model_dump_json(), encoding="utf-8")

    chroma_dir = tmp_path / "chroma"
    with ChromaPassageStore(chroma_dir, embedding_function=_KeywordEmbedding()) as store:
        passages = PassageIndexer(max_words=20, overlap_words=0).index(t, store)

    # Monkeypatch ChromaPassageStore in cli to use our offline embedding
    orig_store_cls = eval_cli.ChromaPassageStore
    monkeypatch.setattr(
        eval_cli,
        "ChromaPassageStore",
        lambda path, collection_name="tattva_passages": orig_store_cls(
            path, collection_name=collection_name, embedding_function=_KeywordEmbedding()
        ),
    )

    note = StructuredNote(
        video_id=EXAMPLE_ID,
        title="Test Video",
        source_url=f"https://www.youtube.com/watch?v={EXAMPLE_ID}",
        transcript_sha256=t.content_sha256,
        summary="Covers RAG.",
        key_ideas=[
            KeyIdea(
                id="idea-1",
                title="RAG",
                summary="RAG retrieves documents from Chroma.",
                citations=[_citation(passages[0].id, 0.0, 20.0, "RAG retrieves documents")],
            )
        ],
        claims=[
            AttributedClaim(
                id="claim-1",
                statement="RAG retrieves documents from Chroma vector store.",
                citations=[_citation(passages[0].id, 0.0, 20.0, "Chroma vector store")],
            )
        ],
        model_name="fake-model",
        prompt_version="2.0",
    )
    note_path = tmp_path / "note.json"
    note_path.write_text(note.model_dump_json(), encoding="utf-8")

    judge = FakeJudgeClient(
        lambda msgs: {
            "grounding_verdict": "supported",
            "citation_supports_statement": True,
            "hedging_preserved": True,
            "assertions": [
                {
                    "assertion_id": "a1",
                    "assertion_text": "Statement.",
                    "status": "supported",
                    "citation_supports_assertion": True,
                    "rationale": "Supported by E0.",
                    "supporting_passage_ids": ["E0"],
                }
            ],
            "rationale": "Supported by E0.",
            "best_supporting_passage_ids": ["E0"],
            "suggested_fix": None,
        }
    )
    monkeypatch.setattr(eval_cli, "LiteLLMClient", fixed_client_factory(judge))

    out_eval = tmp_path / "eval.json"
    rc = eval_cli.main(
        [
            str(note_path),
            "--chroma-dir",
            str(chroma_dir),
            "--transcript",
            str(t_path),
            "--judge-model",
            "fake",
            "--format",
            "json",
            "--out",
            str(out_eval),
        ]
    )
    assert rc == 0
    report = EvaluationReport.model_validate_json(out_eval.read_text(encoding="utf-8"))
    assert report.passed_gate is True
    assert "gate=PASS" in capsys.readouterr().out

    # 3. Judge LLMError -> exit 3
    def boom(*args, **kwargs):
        raise LLMError("judge down")

    monkeypatch.setattr(eval_cli, "LiteLLMClient", fixed_client_factory(FakeJudgeClient(boom)))
    rc_err = eval_cli.main(
        [str(note_path), "--chroma-dir", str(chroma_dir), "--judge-model", "fake"]
    )
    assert rc_err == 3
