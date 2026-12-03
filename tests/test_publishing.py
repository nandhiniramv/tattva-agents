"""Offline tests for Component 7 (MarkdownPublisher and GoogleDrivePublisher)."""

from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import pytest

from conftest import EXAMPLE_ID
from tattva.evaluation.models import EvaluationReport, ItemEvaluation
from tattva.notes.models import AttributedClaim, Citation, KeyIdea, StructuredNote
from tattva.publishing import DrivePublishError, GoogleDrivePublisher, MarkdownPublisher


def _sample_note(*, flagged_claim: bool = False) -> StructuredNote:
    return StructuredNote(
        video_id=EXAMPLE_ID,
        title="Sample Talk",
        channel="Test Channel",
        source_url=f"https://www.youtube.com/watch?v={EXAMPLE_ID}",
        transcript_sha256="a" * 64,
        summary="Overview of grounded note generation.",
        key_ideas=[
            KeyIdea(
                id="idea-1",
                title="Grounded notes",
                summary="Citations link every claim to the transcript.",
                citations=[
                    Citation(
                        passage_id="p0",
                        start_seconds=10.0,
                        end_seconds=30.0,
                        timestamp_url=f"https://www.youtube.com/watch?v={EXAMPLE_ID}&t=10s",
                    )
                ],
            )
        ],
        claims=[
            AttributedClaim(
                id="claim-1",
                statement="Post-training quantization probably reduces weight memory by 75%.",
                speaker_hedging=True,
                flagged=flagged_claim,
                flag_reason="Speaker did not specify exact model size." if flagged_claim else None,
                citations=[
                    Citation(
                        passage_id="p1",
                        start_seconds=45.0,
                        end_seconds=70.0,
                        timestamp_url=f"https://www.youtube.com/watch?v={EXAMPLE_ID}&t=45s",
                    )
                ],
            )
        ],
        model_name="openai/gpt-4o-mini",
        prompt_version="2.0",
        pipeline_mode="pipeline_b",
        revision_count=1 if flagged_claim else 0,
    )


def _sample_eval(*, passed: bool = True) -> EvaluationReport:
    return EvaluationReport(
        video_id=EXAMPLE_ID,
        transcript_sha256="a" * 64,
        pipeline_mode="pipeline_b",
        judge_model="openai/gpt-6.2-sol",
        judge_prompt_version="1.0",
        items=[
            ItemEvaluation(
                item_id="idea-1",
                item_kind="idea",
                statement="Grounded notes",
                deterministic_citations_valid=True,
                citation_supports_statement=True,
                grounding_verdict="supported",
                rationale="Supported.",
                needs_revision=False,
            ),
            ItemEvaluation(
                item_id="claim-1",
                item_kind="claim",
                statement="Post-training quantization probably reduces weight memory by 75%.",
                speaker_hedging=True,
                deterministic_citations_valid=True,
                citation_supports_statement=passed,
                grounding_verdict="supported" if passed else "partially_supported",
                rationale="Ok" if passed else "Missing nuance.",
                needs_revision=not passed,
            ),
        ],
        total_items=2,
        supported_count=2 if passed else 1,
        partially_supported_count=0 if passed else 1,
        unsupported_count=0,
        total_claims=1,
        unsupported_claims_count=0,
        total_citations=2,
        valid_citations_count=2 if passed else 1,
        groundedness=1.0 if passed else 0.5,
        attribution_accuracy=1.0 if passed else 0.5,
        unsupported_claim_rate=0.0,
        passed_gate=passed,
        failing_item_ids=[] if passed else ["claim-1"],
    )


def test_markdown_publisher_renders_clean_and_flagged_notes(tmp_path: Path):
    pub = MarkdownPublisher()

    clean_md = pub.render(_sample_note(flagged_claim=False), _sample_eval(passed=True))
    assert "**Quality Gate:** `PASS`" in clean_md
    assert "⚠️ Needs Verification" not in clean_md
    assert f"https://www.youtube.com/watch?v={EXAMPLE_ID}&t=10s" in clean_md
    assert "*(hedged)*" in clean_md

    flagged_path = tmp_path / "out.md"
    pub.write(flagged_path, _sample_note(flagged_claim=True), _sample_eval(passed=False))
    flagged_md = flagged_path.read_text(encoding="utf-8")
    assert "**Quality Gate:** `FLAGGED`" in flagged_md
    assert "## ⚠️ Needs Verification" in flagged_md
    assert "Speaker did not specify exact model size." in flagged_md


def test_gdrive_publisher_creates_then_updates_same_doc_for_versioning(tmp_path: Path, monkeypatch):
    # Provide a tiny fake googleapiclient.http module so tests don't require gdrive extra installed.
    fake_http = types.ModuleType("googleapiclient.http")

    class _FakeMedia:
        def __init__(self, data, mimetype=None, resumable=False):
            self.data = data
            self.mimetype = mimetype

    fake_http.MediaInMemoryUpload = _FakeMedia
    fake_pkg = types.ModuleType("googleapiclient")
    monkeypatch.setitem(sys.modules, "googleapiclient", fake_pkg)
    monkeypatch.setitem(sys.modules, "googleapiclient.http", fake_http)

    calls: list[tuple[str, dict]] = []

    class _Exec:
        def __init__(self, result):
            self._result = result

        def execute(self):
            return self._result

    class _FakeFiles:
        def create(self, **kwargs):
            calls.append(("create", kwargs))
            return _Exec(
                {
                    "id": "doc-123",
                    "name": kwargs["body"]["name"],
                    "webViewLink": "https://docs.google.com/document/d/doc-123",
                }
            )

        def update(self, **kwargs):
            calls.append(("update", kwargs))
            return _Exec(
                {
                    "id": kwargs["fileId"],
                    "name": kwargs["body"]["name"],
                    "webViewLink": "https://docs.google.com/document/d/doc-123",
                }
            )

    class _FakeService:
        def files(self):
            return _FakeFiles()

    doc_map = tmp_path / "gdrive_docs.json"
    pub = GoogleDrivePublisher(_FakeService(), folder_id="folder-99", doc_map_path=doc_map)

    # First run -> creates Google Doc in folder-99
    r1 = pub.publish(
        video_id=EXAMPLE_ID,
        title="Sample Talk",
        markdown_content="# Baseline A",
        description="mode=baseline_a",
    )
    assert r1.action == "created"
    assert r1.file_id == "doc-123"
    assert calls[0][0] == "create"
    assert calls[0][1]["body"]["parents"] == ["folder-99"]
    assert json.loads(doc_map.read_text())[EXAMPLE_ID]["file_id"] == "doc-123"

    # Second run -> updates the SAME file_id to preserve Google Docs revision history
    r2 = pub.publish(
        video_id=EXAMPLE_ID,
        title="Sample Talk",
        markdown_content="# Pipeline B",
        description="mode=pipeline_b",
    )
    assert r2.action == "updated"
    assert r2.file_id == "doc-123"
    assert calls[1][0] == "update"
    assert calls[1][1]["fileId"] == "doc-123"

    # Third run with IDENTICAL content -> idempotent no-op (skips Drive API update)
    r3 = pub.publish(
        video_id=EXAMPLE_ID,
        title="Sample Talk",
        markdown_content="# Pipeline B",
        description="mode=pipeline_b",
    )
    assert r3.action == "unchanged"
    assert r3.file_id == "doc-123"
    assert len(calls) == 2

    # Legacy string entry in gdrive_docs.json still loads cleanly
    doc_map.write_text(json.dumps({EXAMPLE_ID: "doc-123"}), encoding="utf-8")
    r4 = pub.publish(
        video_id=EXAMPLE_ID,
        title="Sample Talk",
        markdown_content="# Pipeline B v2",
    )
    assert r4.action == "updated"
    assert calls[2][0] == "update"


def test_gdrive_publisher_missing_credentials_raises_clear_error(monkeypatch):
    for var in (
        "GOOGLE_SERVICE_ACCOUNT_JSON",
        "GOOGLE_APPLICATION_CREDENTIALS",
        "GOOGLE_OAUTH_TOKEN_JSON",
    ):
        monkeypatch.delenv(var, raising=False)

    pub = GoogleDrivePublisher.from_env()
    with pytest.raises(DrivePublishError):
        pub._get_service()
