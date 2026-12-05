"""Offline tests for golden annotation templates and Key-idea coverage evaluator."""

from __future__ import annotations

import pytest

from conftest import EXAMPLE_ID, fixed_client_factory
from tattva.evaluation import (
    GoldenClaim,
    GoldenKeyIdea,
    KeyIdeaCoverageEvaluator,
    VideoAnnotation,
    coverage_cli,
    generate_annotation_templates,
)
from tattva.evaluation.coverage import build_annotation_template
from tattva.gateway.models import CaptionTrack, Transcript, TranscriptSegment, VideoMetadata
from tattva.llm.client import LLMMessage, LLMResponse
from tattva.notes.models import AttributedClaim, Citation, KeyIdea, StructuredNote


class _FakeCoverageJudge:
    def __init__(self, handler, model: str = "openai/gpt-6.2-astra"):
        self.handler = handler
        self.model = model

    def complete(self, messages, *, temperature=0.0, json_mode=False, max_tokens=None):
        return LLMResponse(content="{}", model=self.model)

    def complete_structured(
        self,
        messages: list[LLMMessage],
        response_model,
        *,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        max_json_retries: int = 1,
    ):
        return response_model.model_validate(self.handler(messages))


def _sample_transcript() -> Transcript:
    return Transcript(
        video_id=EXAMPLE_ID,
        source_url=f"https://youtu.be/{EXAMPLE_ID}",
        metadata=VideoMetadata(video_id=EXAMPLE_ID, title="Test Talk", channel="Tech"),
        track=CaptionTrack(language_code="en", language="English", is_generated=False),
        segments=[TranscriptSegment(index=0, start=0.0, duration=30.0, text="Test content.")],
    )


def _sample_note() -> StructuredNote:
    return StructuredNote(
        video_id=EXAMPLE_ID,
        title="Test Talk",
        source_url=f"https://www.youtube.com/watch?v={EXAMPLE_ID}",
        transcript_sha256="a" * 64,
        summary="Covers RAG and LangGraph.",
        key_ideas=[
            KeyIdea(
                id="idea-1",
                title="RAG",
                summary="RAG retrieves transcript passages.",
                citations=[
                    Citation(
                        passage_id="p0",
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
                statement="LangGraph bounds retries to one.",
                citations=[
                    Citation(
                        passage_id="p0",
                        start_seconds=0.0,
                        end_seconds=30.0,
                        timestamp_url=f"https://www.youtube.com/watch?v={EXAMPLE_ID}&t=0s",
                    )
                ],
            )
        ],
        model_name="openai/gpt-6.2-sol",
        prompt_version="2.0",
    )


def test_generate_annotation_templates_preserves_existing(tmp_path):
    t_dir = tmp_path / "transcripts"
    a_dir = tmp_path / "annotations"
    t_dir.mkdir()
    (t_dir / f"{EXAMPLE_ID}.json").write_text(
        _sample_transcript().model_dump_json(), encoding="utf-8"
    )

    written = generate_annotation_templates(t_dir, a_dir)
    assert len(written) == 1
    ann = VideoAnnotation.model_validate_json(written[0].read_text(encoding="utf-8"))
    assert len(ann.key_ideas) == 10
    assert len(ann.claims) == 5

    # Modify and ensure overwrite=False preserves human edits
    ann.key_ideas[0].idea = "Annotated human idea"
    written[0].write_text(ann.model_dump_json(), encoding="utf-8")
    assert generate_annotation_templates(t_dir, a_dir, overwrite=False) == []
    reloaded = VideoAnnotation.model_validate_json(written[0].read_text(encoding="utf-8"))
    assert reloaded.key_ideas[0].idea == "Annotated human idea"


def test_key_idea_coverage_evaluator_scores_captured_and_missed():
    note = _sample_note()
    ann = VideoAnnotation(
        video_id=EXAMPLE_ID,
        canonical_url=note.source_url,
        duration_seconds=30.0,
        key_ideas=[
            GoldenKeyIdea(id="gold-idea-1", idea="RAG retrieves transcript passages"),
            GoldenKeyIdea(id="gold-idea-2", idea="LangGraph enforces a one-retry cap"),
            GoldenKeyIdea(id="gold-idea-3", idea="Unmentioned optimization trick"),
        ],
        claims=[GoldenClaim(id="gold-claim-1", claim="One retry max.")],
    )

    def handler(msgs):
        user = msgs[1].content
        if "Unmentioned" in user:
            return {"captured": False, "matched_item_id": None, "rationale": "Not in note."}
        return {"captured": True, "matched_item_id": "idea-1", "rationale": "Captured."}

    report = KeyIdeaCoverageEvaluator(_FakeCoverageJudge(handler)).evaluate(note, ann)
    assert report.total_golden_ideas == 3
    assert report.captured_count == 2
    assert report.key_idea_coverage == pytest.approx(0.6667, abs=1e-4)
    assert report.meets_target is False


def test_coverage_cli_init_and_score(tmp_path, monkeypatch, capsys):
    t_dir = tmp_path / "transcripts"
    a_dir = tmp_path / "annotations"
    t_dir.mkdir()
    (t_dir / f"{EXAMPLE_ID}.json").write_text(
        _sample_transcript().model_dump_json(), encoding="utf-8"
    )

    assert (
        coverage_cli.main(["init", "--transcripts-dir", str(t_dir), "--out-dir", str(a_dir)]) == 0
    )
    ann_path = a_dir / f"{EXAMPLE_ID}.json"
    assert ann_path.is_file()

    # Fill 1 golden idea and score
    ann = VideoAnnotation.model_validate_json(ann_path.read_text(encoding="utf-8"))
    ann.key_ideas[0].idea = "RAG retrieves transcript passages"
    ann_path.write_text(ann.model_dump_json(), encoding="utf-8")

    note_path = tmp_path / "note.json"
    note_path.write_text(_sample_note().model_dump_json(), encoding="utf-8")

    judge = _FakeCoverageJudge(
        lambda msgs: {"captured": True, "matched_item_id": "idea-1", "rationale": "Match."}
    )
    monkeypatch.setattr(coverage_cli, "LiteLLMClient", fixed_client_factory(judge))

    out_file = tmp_path / "cov.json"
    rc = coverage_cli.main(
        [
            "score",
            str(note_path),
            "--annotation",
            str(ann_path),
            "--judge-model",
            "fake",
            "--format",
            "json",
            "--out",
            str(out_file),
        ]
    )
    assert rc == 0
    assert "coverage=100.0%" in capsys.readouterr().out


def test_coverage_cli_score_dir_scores_both_arms_and_skips_blank(tmp_path, monkeypatch):
    a_dir = tmp_path / "annotations"
    notes_dir = tmp_path / "run"
    a_dir.mkdir()
    notes_dir.mkdir()

    filled = build_annotation_template(_sample_transcript(), num_ideas=2)
    filled.key_ideas[0].idea = "RAG retrieves transcript passages"
    (a_dir / f"{EXAMPLE_ID}.json").write_text(filled.model_dump_json(), encoding="utf-8")
    blank = filled.model_copy(update={"video_id": "blankVid001", "key_ideas": []})
    (a_dir / "blankVid001.json").write_text(blank.model_dump_json(), encoding="utf-8")

    note = _sample_note()
    for arm in ("baseline_a", "verified"):
        (notes_dir / f"{EXAMPLE_ID}.{arm}.json").write_text(
            note.model_dump_json(), encoding="utf-8"
        )
    (notes_dir / "blankVid001.verified.json").write_text(
        note.model_copy(update={"video_id": "blankVid001"}).model_dump_json(),
        encoding="utf-8",
    )

    judge = _FakeCoverageJudge(
        lambda msgs: {"captured": True, "matched_item_id": "idea-1", "rationale": "Match."}
    )
    monkeypatch.setattr(coverage_cli, "LiteLLMClient", fixed_client_factory(judge))

    rc = coverage_cli.main(
        [
            "score-dir",
            "--notes-dir",
            str(notes_dir),
            "--annotations-dir",
            str(a_dir),
            "--judge-model",
            "fake",
        ]
    )
    assert rc == 0
    assert (notes_dir / f"{EXAMPLE_ID}.baseline_a.coverage.json").is_file()
    assert (notes_dir / f"{EXAMPLE_ID}.verified.coverage.json").is_file()
    summary = (notes_dir / "coverage_summary.md").read_text(encoding="utf-8")
    assert f"| `{EXAMPLE_ID}` | 1/1 (100.0%) | 1/1 (100.0%) |" in summary
    assert "Skipped (annotation not filled): `blankVid001`" in summary
