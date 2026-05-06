"""LLM client. Provider-aware dispatcher; lazy singleton OpenAI client.

The provider is read from a prompt's params under the key `provider`
(default "openai"). Stubs exist for "gemini" and "claude" — wire them
once the corresponding keys land in `config/secrets.py`.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Any

import openai
from openai import OpenAI

from config import secrets
from module.connection.retry import with_retry

_LLM_RETRYABLE = (
    openai.APIConnectionError,
    openai.APITimeoutError,
    openai.RateLimitError,
    openai.InternalServerError,
)


@lru_cache(maxsize=1)
def get_gpt_client() -> OpenAI:
    return OpenAI(api_key=secrets.OPENAI_API_KEY)


def chat_completion(**kwargs: Any):
    """Dispatch to the configured provider; pops `provider` from kwargs (default 'openai')."""
    provider = kwargs.pop("provider", "openai")
    if provider == "openai":
        return _openai_chat(**kwargs)
    if provider == "gemini":
        raise NotImplementedError("Gemini provider not wired; add GEMINI_API_KEY and implement.")
    if provider == "claude":
        raise NotImplementedError("Claude provider not wired; add ANTHROPIC_API_KEY and implement.")
    raise ValueError(f"Unknown LLM provider: {provider}")


@with_retry(attempts=3, initial_wait=2.0, backoff=2.0, retryable=_LLM_RETRYABLE)
def _openai_chat(**kwargs: Any):
    return get_gpt_client().chat.completions.create(**kwargs)