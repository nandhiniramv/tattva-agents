"""Account-level LLM failures (no credit, bad key) stop work at once instead of retrying."""

from __future__ import annotations

import json
import sys

import pytest

from tattva.evaluation import EvidenceRetriever, NotesEvaluator
from tattva.gateway.models import Transcript
from tattva.llm.client import (
    LiteLLMClient,
    LLMError,
    LLMFatalError,
    LLMMessage,
    is_fatal_llm_error,
)
from tattva.notes.generator import NotesGenerator
from tattva.pipeline import benchmark_cli
from test_pipeline import (
    ScriptedLLM,
    _draft_handler,
    _KeywordEmbedding,
    _scripted_factory,
    _setup_store,
    _transcript,
)

CREDIT = (
    'AnthropicException - {"type":"error","error":{"type":"invalid_request_error",'
    '"message":"Your credit balance is too low to access the Anthropic API."}}'
)


class AuthenticationError(Exception):
    """Same class name LiteLLM uses."""


class RateLimitError(Exception):
    """Same class name LiteLLM uses."""


def test_fatal_detection_covers_account_errors_but_not_rate_limits():
    assert is_fatal_llm_error(Exception(CREDIT))
    assert is_fatal_llm_error(AuthenticationError("bad key"))
    assert is_fatal_llm_error(Exception("Error code: 401 - invalid x-api-key"))
    wrapped = ValueError("section sec-00 failed")
    wrapped.__cause__ = LLMError(CREDIT)
    assert is_fatal_llm_error(wrapped)  # found through the cause chain
    assert not is_fatal_llm_error(RateLimitError("429 rate_limit_error: slow down"))
    assert not is_fatal_llm_error(TimeoutError("timed out"))
    assert not is_fatal_llm_error(None)


def test_client_raises_fatal_error_and_silences_litellm_banner(monkeypatch):
    class FakeLiteLLM:
        drop_params = False
        suppress_debug_info = False

        @staticmethod
        def completion(**kwargs):
            raise Exception(CREDIT)

    monkeypatch.setitem(sys.modules, "litellm", FakeLiteLLM)
    with pytest.raises(LLMFatalError, match="credit balance"):
        LiteLLMClient(model="anthropic/x").complete([LLMMessage(role="user", content="hi")])
    assert FakeLiteLLM.suppress_debug_info is True


def test_judge_does_not_retry_a_fatal_error(tmp_path):
    t, store, passages = _setup_store(tmp_path)
    try:
        note = NotesGenerator(ScriptedLLM(_draft_handler)).generate(t, passages)
        evidence = EvidenceRetriever(store, top_k=2).retrieve_for_note(note)
    finally:
        store.close()

    calls = {"n": 0}

    def judge(messages, response_model):
        calls["n"] += 1
        raise LLMFatalError(CREDIT)

    evaluator = NotesEvaluator(
        ScriptedLLM(judge, model="fake-judge"), max_workers=1, retry_backoff_seconds=0
    )
    with pytest.raises(LLMFatalError):
        evaluator.evaluate(note, evidence)
    assert calls["n"] == 1  # no retries, and the queued items were never sent


def _second_transcript() -> Transcript:
    data = _transcript().model_dump(exclude={"content_sha256"})
    data["video_id"] = data["metadata"]["video_id"] = "BBBBBBBBBBB"
    data["source_url"] = "https://www.youtube.com/watch?v=BBBBBBBBBBB"
    return Transcript.model_validate(data)


def test_benchmark_stops_on_first_fatal_error_with_resume_hint(tmp_path, monkeypatch, capsys):
    tdir = tmp_path / "t"
    tdir.mkdir()
    first, second = _transcript(), _second_transcript()
    for t in sorted((first, second), key=lambda x: x.video_id):
        (tdir / f"{t.video_id}.json").write_text(t.model_dump_json(), encoding="utf-8")

    def broke(messages, response_model):
        raise LLMFatalError(CREDIT)

    llm = ScriptedLLM(broke)
    orig = benchmark_cli.ChromaPassageStore
    monkeypatch.setattr(
        benchmark_cli,
        "ChromaPassageStore",
        lambda path: orig(path, embedding_function=_KeywordEmbedding()),
    )
    monkeypatch.setattr(benchmark_cli, "LiteLLMClient", _scripted_factory(llm))
    out = tmp_path / "out"
    rc = benchmark_cli.main(
        [str(tdir), "--out-dir", str(out), "--max-words", "10", "--overlap-words", "0"]
    )

    assert rc == 1
    summary = json.loads((out / "benchmark_summary.json").read_text(encoding="utf-8"))
    assert len(summary["results"]) == 1  # the second video was never started
    assert summary["results"][0]["fatal"] is True
    err = capsys.readouterr().err
    assert "Stopping the benchmark" in err and "--skip-existing" in err
    a, b = sorted((first.video_id, second.video_id))
    assert f"Not finished: {a}, {b}" in err

