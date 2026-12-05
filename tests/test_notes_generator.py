"""Offline tests for Component 3 (sectioned, checkpointed NotesGenerator)."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest
from pydantic import ValidationError

from conftest import EXAMPLE_ID, EXAMPLE_URL, fixed_client_factory
from tattva.gateway.models import CaptionTrack, Transcript, TranscriptSegment, VideoMetadata
from tattva.indexing.models import Passage
from tattva.indexing.passages import PassageIndexer
from tattva.llm.client import (
    LLMMessage,
    LLMResponse,
    LLMTimeoutError,
    LLMTruncatedError,
)
from tattva.notes.checkpoints import SectionCheckpointStore
from tattva.notes.generator import NotesGenerator, SectionGenerationError
from tattva.notes.models import (
    Citation,
    MergedNotePayload,
    NoteDraftPayload,
    SectionNotePayload,
    StructuredNote,
)
from tattva.notes.sections import SectionConfig, group_passages_into_sections


class CallbackLLMClient:
    """Fake LLM client driven by a handler callback for deterministic testing."""

    def __init__(
        self,
        handler: Callable[[list[LLMMessage], type[Any], int | None], Any],
        model: str = "ollama/qwen3:4b-instruct-2507-q4_K_M",
    ):
        self.handler = handler
        self.model = model
        self.calls: list[dict[str, Any]] = []

    def complete(self, messages, *, temperature=0.0, json_mode=False, max_tokens=None):
        self.calls.append({"messages": messages, "max_tokens": max_tokens})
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
        self.calls.append(
            {
                "messages": messages,
                "response_model": response_model.__name__,
                "max_tokens": max_tokens,
            }
        )
        raw = self.handler(messages, response_model, max_tokens)
        if isinstance(raw, response_model):
            return raw
        return response_model.model_validate(raw)


def _make_transcript(num_segments: int = 2, step_seconds: float = 10.0) -> Transcript:
    segments = [
        TranscriptSegment(
            index=i,
            start=i * step_seconds,
            duration=step_seconds,
            text=(
                f"Segment {i} explains concept {i} in detail. "
                "Grounded generation probably reduces unsupported claims in technical notes."
            ),
        )
        for i in range(num_segments)
    ]
    return Transcript(
        video_id=EXAMPLE_ID,
        source_url=EXAMPLE_URL,
        metadata=VideoMetadata(
            video_id=EXAMPLE_ID,
            title="Agentic Engineering Talk",
            channel="Pragmatic Engineer",
        ),
        track=CaptionTrack(language_code="en", language="English", is_generated=False),
        segments=segments,
    )


def _make_passages(
    count: int, *, step_seconds: float = 60.0, words_each: int = 40
) -> list[Passage]:
    passages: list[Passage] = []
    for i in range(count):
        start = i * step_seconds
        end = start + step_seconds
        filler = " ".join(f"word{i}_{w}" for w in range(words_each))
        passages.append(
            Passage(
                id=f"{EXAMPLE_ID}-p{i:03d}",
                video_id=EXAMPLE_ID,
                text=f"Topic {i} discussion. {filler}.",
                start_seconds=start,
                end_seconds=end,
                segment_start_index=i,
                segment_end_index=i,
                transcript_sha256="a" * 64,
                source_url=EXAMPLE_URL,
                timestamp_url=f"https://www.youtube.com/watch?v={EXAMPLE_ID}&t={int(start)}s",
            )
        )
    return passages


def _default_handler(messages: list[LLMMessage], response_model: type[Any], max_tokens: int | None):
    if response_model is SectionNotePayload:
        return {
            "section_summary": "Section covers core engineering concepts.",
            "items": [
                {
                    "kind": "idea",
                    "title": "Grounded notes",
                    "statement": "Grounded generation keeps notes aligned with transcripts.",
                    "speaker_hedging": False,
                    "passage_ids": ["P0"],
                },
                {
                    "kind": "claim",
                    "title": None,
                    "statement": "Grounded generation probably reduces unsupported claims.",
                    "speaker_hedging": True,
                    "passage_ids": ["P0"],
                },
            ],
        }
    if response_model is MergedNotePayload:
        return {
            "summary": "The talk explains grounded generation and timestamped notes.",
            "key_ideas": [
                {
                    "title": "Grounded notes",
                    "summary": "Grounded generation keeps notes aligned with transcripts.",
                    "speaker_hedging": False,
                    "passage_ids": ["P0"],
                },
                # Duplicate idea should be deduplicated in code
                {
                    "title": "Grounded notes",
                    "summary": "Grounded generation keeps notes aligned with transcripts.",
                    "speaker_hedging": False,
                    "passage_ids": ["P0"],
                },
            ],
            "claims": [
                {
                    "statement": "Grounded generation probably reduces unsupported claims.",
                    "speaker_hedging": True,
                    "passage_ids": ["P0"],
                }
            ],
        }
    raise AssertionError(f"Unexpected response_model: {response_model}")


# ------------------------------------------------------------------ sectioning


def test_group_passages_by_five_minutes_and_token_budget():
    # 12 passages x 60s = 12 minutes -> 3 sections of ~5 min (0-300, 300-600, 600-720)
    passages = _make_passages(12, step_seconds=60.0, words_each=30)
    sections = group_passages_into_sections(
        passages,
        SectionConfig(target_duration_seconds=300.0, context_window_tokens=4096),
    )
    assert len(sections) == 3
    assigned_ids = [p.id for s in sections for p in s.passages]
    assert assigned_ids == [p.id for p in passages]

    # Tight input token budget forces earlier splits even within 5 minutes
    dense_sections = group_passages_into_sections(
        passages,
        SectionConfig(
            target_duration_seconds=300.0,
            context_window_tokens=1500,
            prompt_overhead_tokens=450,
            section_output_tokens=600,
            max_input_tokens=260,
        ),
    )
    assert len(dense_sections) > len(sections)
    assert [p.id for s in dense_sections for p in s.passages] == [p.id for p in passages]


# ------------------------------------------------------- short transcript + code resolution


def test_short_transcript_generates_validated_draft_with_exact_quotes(tmp_path):
    transcript = _make_transcript(num_segments=2, step_seconds=10.0)
    passages = PassageIndexer().build(transcript)
    client = CallbackLLMClient(_default_handler)
    gw = NotesGenerator(
        client,
        checkpoint_store=SectionCheckpointStore(tmp_path),
    )

    note = gw.generate(transcript, passages)
    assert isinstance(note, StructuredNote)
    assert note.video_id == EXAMPLE_ID
    assert note.transcript_sha256 == transcript.content_sha256
    assert note.pipeline_mode == "baseline_a"
    # Duplicate key idea was deduplicated
    assert len(note.key_ideas) == 1
    assert len(note.claims) == 1
    assert note.claims[0].speaker_hedging is True

    # Citations resolve to real source passage IDs, timestamps, URLs, and verbatim quotes
    c = note.claims[0].citations[0]
    assert c.passage_id == passages[0].id
    assert c.start_seconds == passages[0].start_seconds
    assert c.timestamp_url == passages[0].timestamp_url
    assert c.quote is not None and c.quote in passages[0].text

    assert gw.last_run_stats is not None
    assert gw.last_run_stats.section_count == 1
    assert gw.last_run_stats.reused_sections == 0


# ------------------------------------------------------------------ section ID validation


def test_section_rejects_out_of_section_passage_ids_and_retries(tmp_path):
    transcript = _make_transcript(num_segments=2)
    passages = PassageIndexer().build(transcript)
    section_attempts = 0

    def handler(messages, response_model, max_tokens):
        nonlocal section_attempts
        if response_model is SectionNotePayload:
            section_attempts += 1
            bad_or_good = "P99" if section_attempts == 1 else "P0"
            return {
                "section_summary": "Summary.",
                "items": [
                    {
                        "kind": "idea",
                        "title": "T",
                        "statement": "Grounded generation matters.",
                        "passage_ids": [bad_or_good],
                    }
                ],
            }
        return _default_handler(messages, response_model, max_tokens)

    gw = NotesGenerator(
        CallbackLLMClient(handler),
        checkpoint_store=SectionCheckpointStore(tmp_path),
    )
    note = gw.generate(transcript, passages)
    assert section_attempts == 2
    assert note.key_ideas[0].citations[0].passage_id == passages[0].id


# ------------------------------------------------------- timeout/truncation split + checkpoints


@pytest.mark.parametrize("error_cls", [LLMTimeoutError, LLMTruncatedError])
def test_timeout_or_truncation_splits_section_and_rerun_reuses_checkpoints(tmp_path, error_cls):
    transcript = _make_transcript(num_segments=6, step_seconds=60.0)
    passages = _make_passages(6, step_seconds=60.0, words_each=25)
    # Put all 6 passages in 2 sections of 3 passages each (3 min target)
    cfg = SectionConfig(target_duration_seconds=180.0, max_split_depth=2)
    store = SectionCheckpointStore(tmp_path)

    section_calls: list[str] = []

    def handler(messages, response_model, max_tokens):
        if response_model is SectionNotePayload:
            user_text = messages[1].content
            sec_line = [ln for ln in user_text.splitlines() if ln.startswith("Section:")][0]
            sec_id = sec_line.split()[1]
            section_calls.append(sec_id)
            if sec_id == "sec-01":
                raise error_cls("simulated failure on sec-01")
            return _default_handler(messages, response_model, max_tokens)
        return _default_handler(messages, response_model, max_tokens)

    client = CallbackLLMClient(handler)
    gw = NotesGenerator(client, section_config=cfg, checkpoint_store=store)

    note = gw.generate(transcript, passages)
    assert isinstance(note, StructuredNote)
    assert "sec-01" in section_calls
    assert "sec-01a" in section_calls
    assert "sec-01b" in section_calls
    assert gw.last_run_stats is not None
    assert gw.last_run_stats.split_count == 1
    assert gw.last_run_stats.reused_sections == 0

    # Rerun with the exact same settings: all sections are reused from checkpoints!
    section_calls.clear()
    note2 = gw.generate(transcript, passages)
    assert section_calls == []
    assert gw.last_run_stats.reused_sections == gw.last_run_stats.section_count
    assert note2.video_id == note.video_id


def test_unrecoverable_section_error_keeps_completed_checkpoints(tmp_path):
    transcript = _make_transcript(num_segments=6, step_seconds=60.0)
    passages = _make_passages(6, step_seconds=60.0, words_each=25)
    cfg = SectionConfig(target_duration_seconds=180.0, max_split_depth=0)
    store = SectionCheckpointStore(tmp_path)

    fail_sec_01 = True
    called_sections: list[str] = []

    def handler(messages, response_model, max_tokens):
        if response_model is SectionNotePayload:
            sec_line = [ln for ln in messages[1].content.splitlines() if ln.startswith("Section:")][
                0
            ]
            sec_id = sec_line.split()[1]
            called_sections.append(sec_id)
            if sec_id == "sec-01" and fail_sec_01:
                raise LLMTimeoutError("still timed out")
            return _default_handler(messages, response_model, max_tokens)
        return _default_handler(messages, response_model, max_tokens)

    gw = NotesGenerator(CallbackLLMClient(handler), section_config=cfg, checkpoint_store=store)

    with pytest.raises(SectionGenerationError) as exc_info:
        gw.generate(transcript, passages)
    assert exc_info.value.section_id == "sec-01"
    assert "sec-01" in str(exc_info.value)

    # On rerun after issue clears, sec-00 is reused from checkpoint and only sec-01 runs!
    fail_sec_01 = False
    called_sections.clear()
    gw.generate(transcript, passages)
    assert called_sections == ["sec-01"]
    assert gw.last_run_stats is not None
    assert gw.last_run_stats.reused_sections == 1


# ------------------------------------------------------------------ bounded hierarchical merge


def test_hierarchical_merge_runs_when_section_notes_exceed_synthesis_budget(tmp_path):
    transcript = _make_transcript(num_segments=12, step_seconds=60.0)
    passages = _make_passages(12, step_seconds=60.0, words_each=20)
    # 4 sections, tiny synthesis_input_tokens forces group-merge rounds before final synthesis
    cfg = SectionConfig(
        target_duration_seconds=180.0,
        synthesis_input_tokens=512,
    )

    def handler(messages, response_model, max_tokens):
        if response_model is SectionNotePayload:
            import re

            user_text = messages[1].content
            # Pick the first passage alias present in this section or merge group
            aliases = re.findall(r"\bP\d+\b", user_text)
            ref = aliases[0] if aliases else "P0"
            # Return a meaty section summary so 4 sections exceed 512 synthesis tokens
            pad = "detailed technical explanation " * 18
            return {
                "section_summary": f"Summary: {pad}",
                "items": [
                    {
                        "kind": "idea",
                        "title": "Idea",
                        "statement": f"Statement {pad[:80]}",
                        "passage_ids": [ref],
                    }
                ],
            }
        return _default_handler(messages, response_model, max_tokens)

    gw = NotesGenerator(
        CallbackLLMClient(handler),
        section_config=cfg,
        checkpoint_store=SectionCheckpointStore(tmp_path),
    )
    note = gw.generate(transcript, passages)
    assert isinstance(note, StructuredNote)
    assert gw.last_run_stats is not None
    assert gw.last_run_stats.merge_rounds >= 2


# ------------------------------------------------------------------ existing contract tests


def test_citation_rejects_inverted_bounds():
    with pytest.raises(ValidationError):
        Citation(
            passage_id="p1",
            start_seconds=20.0,
            end_seconds=10.0,
            timestamp_url="https://www.youtube.com/watch?v=i1tZN41VKcE&t=20s",
        )


def test_draft_payload_requires_citations():
    with pytest.raises(ValidationError):
        NoteDraftPayload.model_validate(
            {
                "summary": "Ok",
                "key_ideas": [{"title": "T", "summary": "S", "citations": []}],
                "claims": [{"statement": "C", "citations": []}],
            }
        )


def test_json_roundtrip_of_merged_structured_note(tmp_path):
    transcript = _make_transcript(num_segments=2)
    passages = PassageIndexer().build(transcript)
    gw = NotesGenerator(
        CallbackLLMClient(_default_handler),
        checkpoint_store=SectionCheckpointStore(tmp_path),
    )
    note = gw.generate(transcript, passages)
    again = StructuredNote.model_validate_json(json.dumps(note.model_dump(mode="json")))
    assert again.video_id == note.video_id
    assert again.claims[0].citations[0].passage_id == passages[0].id


def test_final_merge_retries_once_on_invalid_passage_id(tmp_path):
    transcript = _make_transcript(num_segments=2)
    passages = PassageIndexer().build(transcript)
    merge_attempts = 0

    def handler(messages, response_model, max_tokens):
        nonlocal merge_attempts
        if response_model is MergedNotePayload:
            merge_attempts += 1
            ref = "P99" if merge_attempts == 1 else "P0"
            return {
                "summary": "Merged summary.",
                "key_ideas": [
                    {
                        "title": "Grounded notes",
                        "summary": "Grounded generation matters.",
                        "passage_ids": [ref],
                    }
                ],
                "claims": [
                    {
                        "statement": "Grounded generation reduces unsupported claims.",
                        "passage_ids": [ref],
                    }
                ],
            }
        return _default_handler(messages, response_model, max_tokens)

    gw = NotesGenerator(
        CallbackLLMClient(handler),
        checkpoint_store=SectionCheckpointStore(tmp_path),
    )
    note = gw.generate(transcript, passages)
    assert merge_attempts == 2
    assert note.claims[0].citations[0].passage_id == passages[0].id


def test_checkpoint_invalidates_when_model_or_section_settings_change(tmp_path):
    transcript = _make_transcript(num_segments=2)
    passages = PassageIndexer().build(transcript)
    store = SectionCheckpointStore(tmp_path)

    gw1 = NotesGenerator(
        CallbackLLMClient(_default_handler, model="ollama/qwen3:4b-instruct-2507-q4_K_M"),
        section_config=SectionConfig(target_duration_seconds=300.0),
        checkpoint_store=store,
    )
    gw1.generate(transcript, passages)
    assert gw1.last_run_stats is not None
    fp1 = gw1.last_run_stats.checkpoint_fingerprint

    # Different model -> new fingerprint, does not reuse old checkpoint
    gw2 = NotesGenerator(
        CallbackLLMClient(_default_handler, model="ollama/qwen2.5:7b-instruct"),
        section_config=SectionConfig(target_duration_seconds=300.0),
        checkpoint_store=store,
    )
    gw2.generate(transcript, passages)
    assert gw2.last_run_stats is not None
    assert gw2.last_run_stats.checkpoint_fingerprint != fp1
    assert gw2.last_run_stats.reused_sections == 0

    # Different section duration -> new fingerprint, does not reuse old checkpoint
    gw3 = NotesGenerator(
        CallbackLLMClient(_default_handler, model="ollama/qwen3:4b-instruct-2507-q4_K_M"),
        section_config=SectionConfig(target_duration_seconds=180.0),
        checkpoint_store=store,
    )
    gw3.generate(transcript, passages)
    assert gw3.last_run_stats is not None
    assert gw3.last_run_stats.checkpoint_fingerprint != fp1
    assert gw3.last_run_stats.reused_sections == 0


def test_noise_only_transcript_raises_clear_value_error(tmp_path):
    noise = Transcript(
        video_id=EXAMPLE_ID,
        source_url=EXAMPLE_URL,
        metadata=VideoMetadata(video_id=EXAMPLE_ID, title="Music Only"),
        track=CaptionTrack(language_code="en", language="English", is_generated=True),
        segments=[
            TranscriptSegment(index=0, start=0.0, duration=3.0, text="[Music]"),
            TranscriptSegment(index=1, start=3.0, duration=3.0, text="[Applause]"),
        ],
    )
    gw = NotesGenerator(
        CallbackLLMClient(_default_handler),
        checkpoint_store=SectionCheckpointStore(tmp_path),
    )
    with pytest.raises(ValueError, match="No indexable passages"):
        gw.generate(noise)


def test_notes_cli_exit_codes_formats_and_refresh(tmp_path, monkeypatch, capsys):
    from tattva.notes import cli as notes_cli

    # 1. Invalid transcript JSON -> exit 2
    bad_file = tmp_path / "bad.json"
    bad_file.write_text("{not valid", encoding="utf-8")
    assert notes_cli.main([str(bad_file)]) == 2

    # 2. Valid transcript -> summary & json formats + checkpoint reuse & --refresh
    transcript = _make_transcript(num_segments=2)
    t_file = tmp_path / "transcript.json"
    t_file.write_text(transcript.model_dump_json(), encoding="utf-8")
    ckpt_dir = tmp_path / "ckpts"
    out_md = tmp_path / "out.md"
    out_json = tmp_path / "out.json"

    fake_client = CallbackLLMClient(_default_handler)
    monkeypatch.setattr(notes_cli, "LiteLLMClient", fixed_client_factory(fake_client))

    rc = notes_cli.main(
        [
            str(t_file),
            "--model",
            "fake",
            "--chroma-dir",
            str(tmp_path / "empty_chroma"),
            "--checkpoint-dir",
            str(ckpt_dir),
            "--format",
            "summary",
            "--out",
            str(out_md),
        ]
    )
    assert rc == 0
    assert "## Key Ideas" in out_md.read_text(encoding="utf-8")
    assert "reused=0" in capsys.readouterr().out

    # Rerun without --refresh reuses checkpoint; --refresh bypasses it
    rc2 = notes_cli.main(
        [
            str(t_file),
            "--model",
            "fake",
            "--chroma-dir",
            str(tmp_path / "empty_chroma"),
            "--checkpoint-dir",
            str(ckpt_dir),
            "--format",
            "json",
            "--out",
            str(out_json),
        ]
    )
    assert rc2 == 0
    assert "reused=1" in capsys.readouterr().out
    assert StructuredNote.model_validate_json(out_json.read_text(encoding="utf-8")).video_id == (
        EXAMPLE_ID
    )

    rc3 = notes_cli.main(
        [
            str(t_file),
            "--model",
            "fake",
            "--chroma-dir",
            str(tmp_path / "empty_chroma"),
            "--checkpoint-dir",
            str(ckpt_dir),
            "--refresh",
            "--out",
            str(out_md),
        ]
    )
    assert rc3 == 0
    assert "reused=0" in capsys.readouterr().out

    # 3. LLM error -> exit 3
    def failing_handler(*args, **kwargs):
        raise LLMTimeoutError("boom")

    monkeypatch.setattr(
        notes_cli, "LiteLLMClient", fixed_client_factory(CallbackLLMClient(failing_handler))
    )
    rc4 = notes_cli.main(
        [
            str(t_file),
            "--model",
            "fake",
            "--chroma-dir",
            str(tmp_path / "empty_chroma"),
            "--checkpoint-dir",
            str(ckpt_dir),
            "--refresh",
        ]
    )
    assert rc4 == 3


def test_resolve_note_budget_scales_with_duration_and_detail():
    from tattva.notes.prompts import resolve_note_budget

    assert resolve_note_budget(600.0, "concise") == (5, 4)
    assert resolve_note_budget(600.0, "standard") == (8, 6)
    assert resolve_note_budget(600.0, "detailed") == (12, 8)
    assert resolve_note_budget(2000.0, "standard") == (12, 8)
    assert resolve_note_budget(5600.0, "concise") == (8, 6)
    assert resolve_note_budget(5600.0, "standard") == (16, 10)
    assert resolve_note_budget(5600.0, "detailed") == (24, 15)


def test_generator_applies_duration_scaled_detail_budget_to_final_merge(tmp_path):
    transcript = _make_transcript(num_segments=2, step_seconds=3000.0)
    passages = PassageIndexer().build(transcript)
    seen_merge_prompts: list[str] = []

    def handler(messages, response_model, max_tokens):
        if response_model is MergedNotePayload:
            seen_merge_prompts.append(messages[0].content + "\n" + messages[1].content)
        return _default_handler(messages, response_model, max_tokens)

    gen = NotesGenerator(
        CallbackLLMClient(handler),
        checkpoint_store=SectionCheckpointStore(tmp_path),
        default_detail="standard",
    )
    gen.generate(transcript, passages)
    assert seen_merge_prompts
    assert "up to 16 key_ideas and up to 10 claims" in seen_merge_prompts[0]
