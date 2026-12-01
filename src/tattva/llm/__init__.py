"""LLM runtime adapter (LiteLLM -> local Ollama/Qwen by default)."""

from tattva.llm.client import (
    DEFAULT_LLM_MODEL,
    DEFAULT_OLLAMA_BASE,
    LiteLLMClient,
    LLMClient,
    LLMError,
    LLMMessage,
    LLMResponse,
    LLMTimeoutError,
    LLMTruncatedError,
    extract_json_object,
)

__all__ = [
    "DEFAULT_LLM_MODEL",
    "DEFAULT_OLLAMA_BASE",
    "LLMClient",
    "LLMError",
    "LLMMessage",
    "LLMResponse",
    "LLMTimeoutError",
    "LLMTruncatedError",
    "LiteLLMClient",
    "extract_json_object",
]
