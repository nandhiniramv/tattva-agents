"""LangSmith observability helpers (opt-in via environment variables).

Tracing is active only when ``LANGSMITH_TRACING=true`` (or
``LANGCHAIN_TRACING_V2=true``). Offline unit tests never emit network traffic.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import Any, TypeVar

F = TypeVar("F", bound=Callable[..., Any])

DEFAULT_LANGSMITH_PROJECT = "tattva"


def is_tracing_enabled() -> bool:
    """Return True when LangSmith tracing is explicitly enabled in the environment."""
    for var in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2"):
        val = os.getenv(var, "").strip().lower()
        if val in {"1", "true", "yes"}:
            return True
    return False


def langsmith_project() -> str:
    return os.getenv("LANGSMITH_PROJECT", DEFAULT_LANGSMITH_PROJECT)


def build_run_config(
    *,
    video_id: str,
    pipeline_mode: str,
    transcript_sha256: str,
    model_name: str | None = None,
    revision_count: int = 0,
    extra_tags: list[str] | None = None,
) -> dict[str, Any]:
    """Build a LangChain/LangGraph/LangSmith runnable config with consistent tags & metadata."""
    tags = [f"mode:{pipeline_mode}", f"video:{video_id}"]
    if model_name:
        tags.append(f"model:{model_name}")
    if extra_tags:
        tags.extend(extra_tags)

    return {
        "run_name": f"tattva-{pipeline_mode}-{video_id}",
        "tags": tags,
        "metadata": {
            "project": langsmith_project(),
            "video_id": video_id,
            "pipeline_mode": pipeline_mode,
            "transcript_sha256": transcript_sha256,
            "model_name": model_name,
            "revision_count": revision_count,
        },
    }


def traceable(
    *,
    name: str | None = None,
    run_type: str = "chain",
) -> Callable[[F], F]:
    """Wrap a function with ``langsmith.traceable`` if installed; safe no-op otherwise."""
    try:
        from langsmith import traceable as _ls_traceable
    except ImportError:
        return lambda fn: fn

    return _ls_traceable(name=name, run_type=run_type)  # type: ignore[return-value]
