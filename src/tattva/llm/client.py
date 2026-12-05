"""LiteLLM-backed model adapter isolating Ollama/Qwen (or OpenAI/Gemini) calls.

All downstream components depend on the small ``LLMClient`` protocol so offline
unit tests can inject a deterministic fake without touching Ollama or network.
"""

from __future__ import annotations

import json
import os
import re
from time import perf_counter
from typing import Any, Literal, Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from tattva.observability import traceable

DEFAULT_LLM_MODEL = "ollama/qwen2.5:7b-instruct"
DEFAULT_OLLAMA_BASE = "http://localhost:11434"
DEFAULT_OLLAMA_NUM_CTX = 8192
# With a reasoning effort set, LiteLLM enables adaptive thinking, and thinking tokens count
# against max_tokens. Callers size max_tokens for the answer only, so add room for
# thinking on top (billed only when used).
THINKING_HEADROOM_TOKENS = {"low": 4000, "medium": 8000, "high": 16000}
DEFAULT_THINKING_HEADROOM = 32000

TModel = TypeVar("TModel", bound=BaseModel)

_CODE_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)


class LLMError(RuntimeError):
    """Raised when the LLM call fails or returns invalid structured output."""


class LLMTimeoutError(LLMError):
    """Raised when the LLM call times out."""


class LLMTruncatedError(LLMError):
    """Raised when the LLM output was cut off before completing valid JSON."""


class LLMFatalError(LLMError):
    """Account-level failure (no credit, bad key, no permission, quota used up).

    Retrying cannot succeed until a person acts, so callers stop instead of retrying.
    Rate limits (429 "rate_limit") are not fatal: they clear and are retried with backoff.
    """


_FATAL_ERROR_TYPES = {"AuthenticationError", "PermissionDeniedError"}
_FATAL_MESSAGE_MARKERS = (
    "credit balance is too low",
    "insufficient_quota",
    "exceeded your current quota",
    "invalid x-api-key",
    "invalid api key",
    "incorrect api key",
    "authentication_error",
    "permission_error",
)


def is_fatal_llm_error(exc: BaseException | None) -> bool:
    """True if ``exc`` or anything in its cause chain is an account-level LLM failure."""
    seen: set[int] = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        if isinstance(exc, LLMFatalError):
            return True
        if type(exc).__name__ in _FATAL_ERROR_TYPES:
            return True
        text = str(exc).lower()
        if any(marker in text for marker in _FATAL_MESSAGE_MARKERS):
            return True
        exc = exc.__cause__ or exc.__context__
    return False


class LLMMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class LLMResponse(BaseModel):
    content: str
    model: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    finish_reason: str | None = None
    time_to_first_token_ms: float | None = None
    response_chunk_count: int = 0
    stream_chunk_count: int = 0
    duration_ms: float = 0.0


def _trace_llm_inputs(inputs: Any) -> dict[str, Any]:
    if not isinstance(inputs, dict):
        return {}
    client = inputs.get("self")
    messages = inputs.get("messages")
    return {
        "model": getattr(client, "model", None),
        "message_count": len(messages) if isinstance(messages, list) else None,
        "json_mode": inputs.get("json_mode"),
        "max_tokens": inputs.get("max_tokens"),
        "temperature": inputs.get("temperature"),
    }


def _trace_llm_outputs(output: Any) -> dict[str, Any]:
    if not isinstance(output, LLMResponse):
        return {}
    return {
        "model": output.model,
        "prompt_tokens": output.prompt_tokens,
        "completion_tokens": output.completion_tokens,
        "finish_reason": output.finish_reason,
        "time_to_first_token_ms": output.time_to_first_token_ms,
        "response_chunk_count": output.response_chunk_count,
        "stream_chunk_count": output.stream_chunk_count,
        "duration_ms": output.duration_ms,
    }


class LLMClient(Protocol):
    model: str

    def complete(
        self,
        messages: list[LLMMessage],
        *,
        temperature: float = 0.0,
        json_mode: bool = False,
        max_tokens: int | None = None,
    ) -> LLMResponse: ...

    def complete_structured(
        self,
        messages: list[LLMMessage],
        response_model: type[TModel],
        *,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        max_json_retries: int = 1,
    ) -> TModel: ...


def extract_json_object(raw_text: str) -> str:
    """Extract a JSON object/array string from raw model output (stripping markdown fences)."""
    text = raw_text.strip()
    if not text:
        raise ValueError("Model returned empty text")

    fence = _CODE_FENCE_RE.search(text)
    if fence:
        text = fence.group(1).strip()

    # If the model wrapped JSON in prose, slice from first '{' to last '}'.
    if not text.startswith(("{", "[")):
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            text = text[start : end + 1]
    return text


def thinking_headroom(reasoning_effort: str | None) -> int:
    """Extra output tokens reserved for thinking at ``reasoning_effort`` (0 when unset)."""
    if not reasoning_effort:
        return 0
    return THINKING_HEADROOM_TOKENS.get(reasoning_effort, DEFAULT_THINKING_HEADROOM)


class LiteLLMClient:
    """LiteLLM wrapper defaulting to local Ollama/Qwen."""

    def __init__(
        self,
        model: str | None = None,
        *,
        api_base: str | None = None,
        timeout: float = 300.0,
        reasoning_effort: str | None = None,
    ):
        self.model = model or os.getenv("TATTVA_LLM_MODEL", DEFAULT_LLM_MODEL)
        if api_base is not None:
            self.api_base: str | None = api_base
        elif self.model.startswith(("ollama/", "ollama_chat/")):
            self.api_base = os.getenv("OLLAMA_API_BASE", DEFAULT_OLLAMA_BASE)
        else:
            self.api_base = None
        self.timeout = timeout
        self.reasoning_effort = reasoning_effort

    @classmethod
    def from_env(
        cls,
        *,
        role: Literal["generator", "judge"] = "generator",
        model: str | None = None,
    ) -> LiteLLMClient:
        """Build a client from .env; ``model`` overrides the model but keeps the role's effort."""
        if not model and role == "judge":
            model = (os.getenv("TATTVA_JUDGE_MODEL") or "").strip()
            if not model:
                # Never fall back to the generator model: a self-judging model would
                # silently bias groundedness scores.
                raise ValueError(
                    "TATTVA_JUDGE_MODEL is not set; set it in .env or pass --judge-model "
                    "(use a different model from the generator)."
                )
        elif not model:
            model = os.getenv("TATTVA_LLM_MODEL", DEFAULT_LLM_MODEL)
        effort_var = (
            "TATTVA_JUDGE_REASONING_EFFORT" if role == "judge" else "TATTVA_REASONING_EFFORT"
        )
        # Each role reads only its own effort; unset means the model's default.
        raw_effort = os.getenv(effort_var) or ""
        return cls(model=model, reasoning_effort=raw_effort.strip() or None)

    @traceable(
        name="litellm.complete",
        run_type="llm",
        process_inputs=_trace_llm_inputs,
        process_outputs=_trace_llm_outputs,
    )
    def complete(
        self,
        messages: list[LLMMessage],
        *,
        temperature: float = 0.0,
        json_mode: bool = False,
        max_tokens: int | None = 4096,
    ) -> LLMResponse:
        import litellm

        litellm.drop_params = True
        # Our own errors say what failed; LiteLLM's "Give Feedback / Get Help" banner on every
        # failed call only floods the logs.
        litellm.suppress_debug_info = True
        is_ollama = self.model.startswith(("ollama/", "ollama_chat/"))
        # Prefer Ollama's /api/chat endpoint so chat stop tokens work reliably.
        litellm_model = (
            f"ollama_chat/{self.model.removeprefix('ollama/')}"
            if self.model.startswith("ollama/")
            else self.model
        )

        kwargs: dict[str, Any] = {
            "model": litellm_model,
            "messages": [m.model_dump() for m in messages],
            "temperature": temperature,
            "timeout": self.timeout,
        }
        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens + thinking_headroom(self.reasoning_effort)
        if self.reasoning_effort:
            kwargs["reasoning_effort"] = self.reasoning_effort
        if self.api_base:
            kwargs["api_base"] = self.api_base
        if is_ollama:
            num_ctx = int(os.getenv("TATTVA_OLLAMA_NUM_CTX", str(DEFAULT_OLLAMA_NUM_CTX)))
            kwargs["num_ctx"] = num_ctx
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        provider = self.model.split("/", maxsplit=1)[0] if "/" in self.model else "openai"
        if provider == "openai":
            kwargs["stream_options"] = {"include_usage": True}
        kwargs["stream"] = True

        started = perf_counter()
        content_parts: list[str] = []
        model_name = self.model
        prompt_tokens: int | None = None
        completion_tokens: int | None = None
        finish_reason: str | None = None
        first_token_at: float | None = None
        response_chunk_count = 0
        stream_chunk_count = 0
        try:
            stream = litellm.completion(**kwargs)
            for chunk in stream:
                stream_chunk_count += 1
                model_name = getattr(chunk, "model", None) or model_name
                choices = getattr(chunk, "choices", None) or []
                if choices:
                    choice = choices[0]
                    delta = getattr(choice, "delta", None)
                    content = getattr(delta, "content", None)
                    if isinstance(content, str) and content:
                        if first_token_at is None:
                            first_token_at = perf_counter()
                        response_chunk_count += 1
                        content_parts.append(content)
                    finish_reason = getattr(choice, "finish_reason", None) or finish_reason

                usage = getattr(chunk, "usage", None)
                if usage is not None:
                    prompt_tokens = getattr(usage, "prompt_tokens", None) or prompt_tokens
                    completion_tokens = (
                        getattr(usage, "completion_tokens", None) or completion_tokens
                    )
        except Exception as exc:  # noqa: BLE001
            raw_name = self.model.removeprefix("ollama_chat/").removeprefix("ollama/")
            hint = (
                f" (Is Ollama running at {self.api_base}? Try: `ollama serve` and "
                f"`ollama pull {raw_name}`)"
                if is_ollama
                else ""
            )
            msg = f"LLM call to {self.model!r} failed: {exc}{hint}"
            is_timeout = isinstance(exc, TimeoutError) or "timeout" in type(exc).__name__.lower()
            if is_fatal_llm_error(exc):
                raise LLMFatalError(msg) from exc
            if is_timeout or "timed out" in str(exc).lower():
                raise LLMTimeoutError(msg) from exc
            raise LLMError(msg) from exc

        finished = perf_counter()
        return LLMResponse(
            content="".join(content_parts),
            model=model_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            finish_reason=finish_reason,
            time_to_first_token_ms=(
                round((first_token_at - started) * 1000, 3)
                if first_token_at is not None
                else None
            ),
            response_chunk_count=response_chunk_count,
            stream_chunk_count=stream_chunk_count,
            duration_ms=round((finished - started) * 1000, 3),
        )

    def complete_structured(
        self,
        messages: list[LLMMessage],
        response_model: type[TModel],
        *,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        max_json_retries: int = 1,
    ) -> TModel:
        """Call the model in JSON mode and validate against ``response_model``."""
        conversation = list(messages)
        last_error: Exception | None = None
        was_truncated = False

        for attempt in range(max_json_retries + 1):
            resp = self.complete(
                conversation,
                temperature=temperature,
                json_mode=True,
                max_tokens=max_tokens,
            )
            if resp.finish_reason == "length":
                was_truncated = True
            try:
                json_text = extract_json_object(resp.content)
                data = json.loads(json_text)
                return response_model.model_validate(data)
            except (ValueError, json.JSONDecodeError, ValidationError) as exc:
                last_error = exc
                if isinstance(exc, json.JSONDecodeError) and (
                    "unterminated" in exc.msg.lower() or exc.pos >= max(0, len(exc.doc) - 2)
                ):
                    was_truncated = True
                if was_truncated:
                    raise LLMTruncatedError(
                        f"Model {self.model!r} truncated {response_model.__name__} JSON "
                        f"(max_tokens={max_tokens}): {exc}"
                    ) from exc
                if attempt >= max_json_retries:
                    break
                conversation = [
                    *conversation,
                    LLMMessage(role="assistant", content=resp.content),
                    LLMMessage(
                        role="user",
                        content=(
                            "Your previous response did not match the required JSON schema.\n"
                            f"Validation error: {exc}\n"
                            "Return ONLY a valid JSON object matching the schema, with no prose."
                        ),
                    ),
                ]

        raise LLMError(
            f"Model {self.model!r} failed to produce valid {response_model.__name__} JSON "
            f"after {max_json_retries + 1} attempt(s): {last_error}"
        ) from last_error
