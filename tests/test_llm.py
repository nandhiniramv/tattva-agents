"""Offline tests for the LiteLLM adapter and LangSmith observability helpers."""

from __future__ import annotations

import json
import sys
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from tattva.llm.client import (
    DEFAULT_LLM_MODEL,
    DEFAULT_OLLAMA_BASE,
    LiteLLMClient,
    LLMError,
    LLMMessage,
    LLMResponse,
    _trace_llm_outputs,
    extract_json_object,
)
from tattva.observability import build_run_config, is_tracing_enabled


class _SampleOut(BaseModel):
    answer: str
    score: int


def test_extract_json_object_handles_fences_and_prose():
    assert extract_json_object('```json\n{"a": 1}\n```') == '{"a": 1}'
    assert extract_json_object('Here you go:\n{"a": 1}\nThanks!') == '{"a": 1}'
    with pytest.raises(ValueError):
        extract_json_object("   ")


def test_litellm_client_defaults_to_local_ollama(monkeypatch):
    monkeypatch.delenv("TATTVA_LLM_MODEL", raising=False)
    monkeypatch.delenv("TATTVA_JUDGE_MODEL", raising=False)
    monkeypatch.delenv("OLLAMA_API_BASE", raising=False)

    client = LiteLLMClient.from_env()
    assert client.model == DEFAULT_LLM_MODEL
    assert client.api_base == DEFAULT_OLLAMA_BASE


def test_judge_role_requires_explicit_model(monkeypatch):
    monkeypatch.setenv("TATTVA_LLM_MODEL", "anthropic/claude-sonnet-5-5")
    monkeypatch.delenv("TATTVA_JUDGE_MODEL", raising=False)
    with pytest.raises(ValueError, match="TATTVA_JUDGE_MODEL"):
        LiteLLMClient.from_env(role="judge")


def test_model_override_keeps_role_effort(monkeypatch):
    monkeypatch.setenv("TATTVA_REASONING_EFFORT", "high")
    monkeypatch.setenv("TATTVA_JUDGE_REASONING_EFFORT", "medium")
    monkeypatch.delenv("TATTVA_JUDGE_MODEL", raising=False)

    gen = LiteLLMClient.from_env(model="anthropic/claude-sonnet-5-5")
    judge = LiteLLMClient.from_env(role="judge", model="anthropic/claude-opus-5-5")
    assert (gen.model, gen.reasoning_effort) == ("anthropic/claude-sonnet-5-5", "high")
    assert (judge.model, judge.reasoning_effort) == ("anthropic/claude-opus-5-5", "medium")

    # The judge never inherits the generator's effort; unset means the model default.
    monkeypatch.delenv("TATTVA_JUDGE_REASONING_EFFORT")
    assert LiteLLMClient.from_env(role="judge", model="x/judge").reasoning_effort is None


def test_litellm_client_role_override(monkeypatch):
    monkeypatch.setenv("TATTVA_LLM_MODEL", "ollama/qwen2.5:7b-instruct")
    monkeypatch.setenv("TATTVA_JUDGE_MODEL", "gemini/gemini-2.5-flash")

    gen = LiteLLMClient.from_env(role="generator")
    judge = LiteLLMClient.from_env(role="judge")
    assert gen.model == "ollama/qwen2.5:7b-instruct"
    assert gen.api_base == DEFAULT_OLLAMA_BASE
    assert judge.model == "gemini/gemini-2.5-flash"
    assert judge.api_base is None


def test_complete_streams_and_records_model_ttft_and_chunk_counts(monkeypatch):
    chunks = [
        SimpleNamespace(
            model="served-model",
            choices=[SimpleNamespace(delta=SimpleNamespace(content=None), finish_reason=None)],
            usage=None,
        ),
        SimpleNamespace(
            model="served-model",
            choices=[SimpleNamespace(delta=SimpleNamespace(content="hello"), finish_reason=None)],
            usage=None,
        ),
        SimpleNamespace(
            model="served-model",
            choices=[
                SimpleNamespace(delta=SimpleNamespace(content=" world"), finish_reason="stop")
            ],
            usage=SimpleNamespace(prompt_tokens=7, completion_tokens=2),
        ),
    ]
    captured: dict = {}

    class FakeLiteLLM:
        drop_params = False

        @staticmethod
        def completion(**kwargs):
            captured.update(kwargs)
            return iter(chunks)

    monkeypatch.setitem(sys.modules, "litellm", FakeLiteLLM)

    response = LiteLLMClient(model="openai/example").complete(
        [LLMMessage(role="user", content="hello")]
    )

    assert response.content == "hello world"
    assert response.model == "served-model"
    assert response.time_to_first_token_ms is not None
    assert response.duration_ms >= response.time_to_first_token_ms
    assert response.response_chunk_count == 2
    assert response.stream_chunk_count == 3
    assert response.prompt_tokens == 7
    assert response.completion_tokens == 2
    assert captured["stream"] is True
    assert captured["stream_options"] == {"include_usage": True}
    assert _trace_llm_outputs(response) == {
        "model": "served-model",
        "prompt_tokens": 7,
        "completion_tokens": 2,
        "finish_reason": "stop",
        "time_to_first_token_ms": response.time_to_first_token_ms,
        "response_chunk_count": 2,
        "stream_chunk_count": 3,
        "duration_ms": response.duration_ms,
    }


def test_complete_wraps_stream_iteration_errors(monkeypatch):
    class FakeLiteLLM:
        drop_params = False

        @staticmethod
        def completion(**kwargs):
            def failing_stream():
                yield SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            delta=SimpleNamespace(content="partial"), finish_reason=None
                        )
                    ],
                    usage=None,
                )
                raise TimeoutError("timed out")

            return failing_stream()

    monkeypatch.setitem(sys.modules, "litellm", FakeLiteLLM)

    with pytest.raises(LLMError, match="timed out"):
        LiteLLMClient(model="openai/example").complete(
            [LLMMessage(role="user", content="hello")]
        )


def test_complete_structured_retries_once_on_bad_json():
    responses = iter(
        [
            LLMResponse(content="not valid json", model="fake-qwen"),
            LLMResponse(content=json.dumps({"answer": "ok", "score": 5}), model="fake-qwen"),
        ]
    )
    calls = 0

    class StubClient(LiteLLMClient):
        def complete(self, messages, *, temperature=0.0, json_mode=False, max_tokens=None):
            nonlocal calls
            calls += 1
            return next(responses)

    client = StubClient(model="fake-qwen")
    result = client.complete_structured(
        [LLMMessage(role="user", content="hi")],
        _SampleOut,
        max_json_retries=1,
    )
    assert calls == 2
    assert result == _SampleOut(answer="ok", score=5)


def test_complete_structured_raises_llm_error_after_retries():
    class AlwaysBadClient(LiteLLMClient):
        def complete(self, messages, *, temperature=0.0, json_mode=False, max_tokens=None):
            return LLMResponse(content='{"wrong": true}', model="fake-qwen")

    client = AlwaysBadClient(model="fake-qwen")
    with pytest.raises(LLMError, match="_SampleOut"):
        client.complete_structured(
            [LLMMessage(role="user", content="hi")],
            _SampleOut,
            max_json_retries=1,
        )


def test_observability_helpers(monkeypatch):
    monkeypatch.delenv("LANGSMITH_TRACING", raising=False)
    monkeypatch.delenv("LANGCHAIN_TRACING_V2", raising=False)
    assert is_tracing_enabled() is False

    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGSMITH_PROJECT", "tattva-eval")
    assert is_tracing_enabled() is True

    cfg = build_run_config(
        video_id="aircAruvnKk",
        pipeline_mode="pipeline_b",
        transcript_sha256="abc123",
        model_name="openai/gpt-6.2-sol",
        judge_model="openai/gpt-6.2-astra",
        prompt_version="2.0",
        judge_prompt_version="1.0",
        thread_id="aircAruvnKk:abc123",
        recursion_limit=10,
        revision_count=1,
    )
    assert cfg["run_name"] == "tattva-pipeline_b-aircAruvnKk"
    assert cfg["recursion_limit"] == 10
    assert cfg["configurable"]["thread_id"] == "aircAruvnKk:abc123"
    assert "mode:pipeline_b" in cfg["tags"]
    assert cfg["metadata"]["project"] == "tattva-eval"
    assert cfg["metadata"]["revision_count"] == 1
    assert cfg["metadata"]["judge_model"] == "openai/gpt-6.2-astra"
    assert cfg["metadata"]["prompt_version"] == "2.0"
    assert cfg["metadata"]["judge_prompt_version"] == "1.0"
    assert cfg["metadata"]["embedding_model"]
    assert cfg["metadata"]["git_sha"]


def test_reasoning_effort_adds_thinking_headroom_to_max_tokens(monkeypatch):
    captured: dict = {}
    chunk = SimpleNamespace(
        model="m",
        choices=[SimpleNamespace(delta=SimpleNamespace(content="{}"), finish_reason="stop")],
        usage=None,
    )

    class FakeLiteLLM:
        drop_params = False

        @staticmethod
        def completion(**kwargs):
            captured.update(kwargs)
            return iter([chunk])

    monkeypatch.setitem(sys.modules, "litellm", FakeLiteLLM)
    msgs = [LLMMessage(role="user", content="hi")]

    LiteLLMClient(model="anthropic/x", reasoning_effort="medium").complete(msgs, max_tokens=1800)
    assert captured["max_tokens"] == 1800 + 8000
    assert captured["reasoning_effort"] == "medium"

    captured.clear()
    LiteLLMClient(model="anthropic/x").complete(msgs, max_tokens=1800)
    assert captured["max_tokens"] == 1800  # no effort -> no thinking -> no headroom
