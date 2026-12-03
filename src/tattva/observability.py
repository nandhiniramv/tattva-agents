"""LangSmith observability helpers (opt-in via environment variables).

Tracing is active only when ``LANGSMITH_TRACING=true`` (or
``LANGCHAIN_TRACING_V2=true``). Offline unit tests never emit network traffic.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable
from functools import lru_cache
from typing import Any, TypeVar

F = TypeVar("F", bound=Callable[..., Any])
TraceProcessor = Callable[[Any], Any]

DEFAULT_LANGSMITH_PROJECT = "tattva"
DEFAULT_EMBEDDING_MODEL = "chroma/all-MiniLM-L6-v2"


def is_tracing_enabled() -> bool:
    """Return True when LangSmith tracing is explicitly enabled in the environment."""
    for var in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2"):
        val = os.getenv(var, "").strip().lower()
        if val in {"1", "true", "yes"}:
            return True
    return False


def langsmith_project() -> str:
    return os.getenv("LANGSMITH_PROJECT", DEFAULT_LANGSMITH_PROJECT)


@lru_cache(maxsize=1)
def get_git_sha() -> str:
    """Return the current short git SHA (cached), or ``'unknown'`` if unavailable."""
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2.0,
        )
        return out.strip() or "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"


def build_run_config(
    *,
    video_id: str,
    pipeline_mode: str,
    transcript_sha256: str,
    model_name: str | None = None,
    judge_model: str | None = None,
    embedding_model: str = DEFAULT_EMBEDDING_MODEL,
    prompt_version: str | None = None,
    judge_prompt_version: str | None = None,
    revision_count: int = 0,
    thread_id: str | None = None,
    recursion_limit: int = 10,
    extra_tags: list[str] | None = None,
) -> dict[str, Any]:
    """Build a LangChain/LangGraph/LangSmith runnable config with pinned version metadata."""
    git_sha = get_git_sha()
    tags = [f"mode:{pipeline_mode}", f"video:{video_id}", f"git:{git_sha}"]
    if model_name:
        tags.append(f"model:{model_name}")
    if judge_model:
        tags.append(f"judge:{judge_model}")
    if extra_tags:
        tags.extend(extra_tags)

    configurable: dict[str, Any] = {}
    if thread_id:
        configurable["thread_id"] = thread_id

    return {
        "run_name": f"tattva-{pipeline_mode}-{video_id}",
        "tags": tags,
        "recursion_limit": recursion_limit,
        "configurable": configurable,
        "metadata": {
            "project": langsmith_project(),
            "video_id": video_id,
            "pipeline_mode": pipeline_mode,
            "transcript_sha256": transcript_sha256,
            "model_name": model_name,
            "judge_model": judge_model,
            "embedding_model": embedding_model,
            "prompt_version": prompt_version,
            "judge_prompt_version": judge_prompt_version,
            "git_sha": git_sha,
            "revision_count": revision_count,
        },
    }


def traceable(
    *,
    name: str | None = None,
    run_type: str = "chain",
    process_inputs: TraceProcessor | None = None,
    process_outputs: TraceProcessor | None = None,
) -> Callable[[F], F]:
    """Wrap a function with ``langsmith.traceable`` if installed; safe no-op otherwise."""
    try:
        from langsmith import traceable as _ls_traceable
    except ImportError:
        return lambda fn: fn

    return _ls_traceable(
        name=name,
        run_type=run_type,
        process_inputs=process_inputs,
        process_outputs=process_outputs,
    )  # type: ignore[return-value]
