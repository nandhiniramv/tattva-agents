from __future__ import annotations

import json

from tattva.evaluation import rejudge
from tattva.evaluation.models import EvaluationReport
from test_pipeline import (
    ScriptedLLM,
    _always_vs_usually_judge,
    _KeywordEmbedding,
    _revising_gen,
    _scripted_factory,
    _transcript,
)


def _handler(messages, response_model):
    if response_model.__name__ == "JudgeItemPayload":
        return _always_vs_usually_judge(messages, response_model)
    return _revising_gen(messages, response_model)


def _patch_store(monkeypatch, module):
    orig = module.ChromaPassageStore
    monkeypatch.setattr(
        module,
        "ChromaPassageStore",
        lambda path: orig(path, embedding_function=_KeywordEmbedding()),
    )


def _benchmark_run(tmp_path, monkeypatch):
    from tattva.pipeline import benchmark_cli

    t = _transcript()
    tdir = tmp_path / "transcripts"
    tdir.mkdir()
    (tdir / f"{t.video_id}.json").write_text(t.model_dump_json(), encoding="utf-8")
    _patch_store(monkeypatch, benchmark_cli)
    monkeypatch.setattr(benchmark_cli, "LiteLLMClient", _scripted_factory(ScriptedLLM(_handler)))
    out_dir = tmp_path / "bench"
    rc = benchmark_cli.main(
        [str(tdir), "--out-dir", str(out_dir), "--max-words", "10", "--overlap-words", "0"]
    )
    assert rc == 0
    return t, tdir, out_dir


def test_output_label_names_full_rescore_or_second_judge():
    assert rejudge.output_label("anthropic/claude-opus-5-5", "anthropic/claude-opus-5-5") == (
        "full_rescore"
    )
    assert rejudge.output_label("openai/gpt-6.2-astra", "anthropic/claude-opus-5-5") == (
        "rejudge_gpt-6-2-astra"
    )


def test_full_rescore_rejudges_every_item_and_keeps_originals(tmp_path, monkeypatch):
    t, tdir, out_dir = _benchmark_run(tmp_path, monkeypatch)
    vid = t.video_id
    original = (out_dir / f"{vid}.verified.eval.json").read_bytes()

    judge = ScriptedLLM(_handler)  # same model name as the run's judge -> full re-score
    _patch_store(monkeypatch, rejudge)
    monkeypatch.setattr(rejudge, "LiteLLMClient", _scripted_factory(judge))
    rc = rejudge.main(
        [str(out_dir), "--transcripts-dir", str(tdir), "--chroma-dir", str(tmp_path / "rc")]
    )

    assert rc == 0
    assert (out_dir / f"{vid}.verified.eval.json").read_bytes() == original
    rescored = EvaluationReport.model_validate_json(
        (out_dir / f"{vid}.verified.full_rescore.eval.json").read_text(encoding="utf-8")
    )
    note = json.loads((out_dir / f"{vid}.verified.json").read_text(encoding="utf-8"))
    expected = 1 + len(note["key_ideas"]) + len(note["claims"])
    assert rescored.total_items == expected
    assert rescored.pipeline_mode == "pipeline_b"
    assert not (out_dir / f"{vid}.baseline_a.full_rescore.eval.json").exists()  # default arm
    rows = json.loads((out_dir / "rejudge_full_rescore_summary.json").read_text(encoding="utf-8"))
    assert [r["arm"] for r in rows] == ["verified"]
    assert 0.0 <= rows[0]["verdict_agreement"] <= 1.0
    assert "Re-judge summary" in (out_dir / "rejudge_full_rescore_summary.md").read_text(
        encoding="utf-8"
    )

    # --skip-existing reuses the saved re-score without calling the judge again.
    judge.calls.clear()
    assert rejudge.main([str(out_dir), "--transcripts-dir", str(tdir), "--skip-existing",
                         "--chroma-dir", str(tmp_path / "rc")]) == 0
    assert judge.calls == []


def test_second_judge_rejudges_both_arms_under_its_own_label(tmp_path, monkeypatch):
    t, tdir, out_dir = _benchmark_run(tmp_path, monkeypatch)
    _patch_store(monkeypatch, rejudge)
    monkeypatch.setattr(
        rejudge, "LiteLLMClient", _scripted_factory(ScriptedLLM(_handler, model="x/other-judge"))
    )
    rc = rejudge.main(
        [str(out_dir), "--arms", "verified", "baseline_a", "--transcripts-dir", str(tdir),
         "--chroma-dir", str(tmp_path / "rc")]
    )
    assert rc == 0
    for arm in ("verified", "baseline_a"):
        report = EvaluationReport.model_validate_json(
            (out_dir / f"{t.video_id}.{arm}.rejudge_other-judge.eval.json").read_text(
                encoding="utf-8"
            )
        )
        assert report.judge_model == "x/other-judge"
    md = (out_dir / "rejudge_rejudge_other-judge_summary.md").read_text(encoding="utf-8")
    assert "baseline_a" in md and "**mean**" in md


def test_missing_transcript_is_reported_as_failure(tmp_path, monkeypatch):
    _, _, out_dir = _benchmark_run(tmp_path, monkeypatch)
    _patch_store(monkeypatch, rejudge)
    monkeypatch.setattr(rejudge, "LiteLLMClient", _scripted_factory(ScriptedLLM(_handler)))
    rc = rejudge.main(
        [str(out_dir), "--transcripts-dir", str(tmp_path / "nowhere"),
         "--chroma-dir", str(tmp_path / "rc")]
    )
    assert rc == 1
    assert rejudge.main([str(tmp_path / "empty_dir_missing")]) == 2


def test_full_rescore_ignores_pipeline_flags(tmp_path, monkeypatch):
    """Flags are pipeline output: a re-score must not downgrade flagged items or judge the
    summary's flag note."""
    t, tdir, out_dir = _benchmark_run(tmp_path, monkeypatch)
    vid = t.video_id
    note_path = out_dir / f"{vid}.verified.json"
    note = json.loads(note_path.read_text(encoding="utf-8"))
    for item in note["key_ideas"] + note["claims"]:
        item["flagged"], item["flag_reason"] = True, "pipeline flag"
    note["summary"] += "\n\n[⚠️ Needs Verification: pipeline flag]"
    note_path.write_text(json.dumps(note), encoding="utf-8")

    seen: list[str] = []

    def judge(messages, response_model):
        seen.append(messages[1].content)
        return _handler(messages, response_model)

    _patch_store(monkeypatch, rejudge)
    monkeypatch.setattr(rejudge, "LiteLLMClient", _scripted_factory(ScriptedLLM(judge)))
    assert rejudge.main(
        [str(out_dir), "--transcripts-dir", str(tdir), "--chroma-dir", str(tmp_path / "rc")]
    ) == 0

    assert seen and not any("Needs Verification" in s.split("Transcript evidence")[0] for s in seen)
    rescored = EvaluationReport.model_validate_json(
        (out_dir / f"{vid}.verified.full_rescore.eval.json").read_text(encoding="utf-8")
    )
    # The scripted judge supports everything except "always requires" statements, so with
    # flags ignored at least one flagged item must now score as supported.
    assert rescored.supported_count >= 1


def test_find_transcript_skips_another_videos_generic_transcript(tmp_path):
    t = _transcript()
    other, mine = tmp_path / "other_pilot", tmp_path / "my_pilot"
    other.mkdir()
    mine.mkdir()
    (other / "transcript.json").write_text(json.dumps({"video_id": "zzzzzzzzzzz"}), "utf-8")
    (mine / "transcript.json").write_text(t.model_dump_json(), encoding="utf-8")
    note = tmp_path / "run" / f"{t.video_id}.verified.json"
    assert rejudge.find_transcript(t.video_id, note, [other, mine]) == mine / "transcript.json"
    assert rejudge.find_transcript(t.video_id, note, [other]) is None
