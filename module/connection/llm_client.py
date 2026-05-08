"""LLM client. Provider-aware dispatcher; lazy singleton clients per provider.

Set `provider` in a prompt's .params.json ("openai", "claude", "gemini").
All failures are normalised to LLMClientError after retries are exhausted.

LLM call logging:
  Call configure_llm_logging(path) once per workspace run. Every subsequent
  chat_completion call writes a txt log to <path>/<model>_NNN.txt.
"""
from __future__ import annotations

import json
import threading
from functools import lru_cache
from pathlib import Path
from typing import Any

import anthropic
import openai
from google import genai as _google_genai
from google.genai import types as _gt
from openai import OpenAI

from config import secrets
from module.connection.retry import with_retry


class LLMClientError(Exception):
    """Unified error raised by all LLM providers after retries are exhausted."""


# ── LLM call logging ──────────────────────────────────────────────────────────

_log_dir: Path | None = None
_log_lock = threading.Lock()
_DIVIDER = "-" * 60


def configure_llm_logging(log_dir: Path) -> None:
    """Point the logger at a workspace's logs/llm directory. Call once per run."""
    global _log_dir
    _log_dir = log_dir
    log_dir.mkdir(parents=True, exist_ok=True)


def _next_log_path(model: str) -> Path:
    """Return the next available <log_dir>/<model>_NNN.txt path (thread-safe)."""
    safe_model = model.replace("/", "-").replace(" ", "-")
    existing = list(_log_dir.glob(f"{safe_model}_*.txt"))  # type: ignore[union-attr]
    nums = []
    for f in existing:
        try:
            nums.append(int(f.stem.rsplit("_", 1)[-1]))
        except ValueError:
            pass
    n = max(nums) + 1 if nums else 0
    return _log_dir / f"{safe_model}_{n:03d}.txt"  # type: ignore[operator]


def _write_llm_log(model: str, params: dict, messages: list[dict], raw_text: str) -> None:
    if _log_dir is None:
        return
    with _log_lock:
        path = _next_log_path(model)
        path.touch()

    lines: list[str] = []

    lines.append(f"Model: {model}")
    for k, v in params.items():
        lines.append(f"{k.replace('_', ' ').title()}: {v}")
    lines.append("")

    for msg in messages:
        lines.append(f"[{msg['role'].upper()}]")
        lines.append(msg["content"])
        lines.append("")

    lines.append(_DIVIDER)
    lines.append("")
    lines.append(raw_text)

    path.write_text("\n".join(lines), encoding="utf-8")


# ── OpenAI ────────────────────────────────────────────────────────────────────

_OPENAI_RETRYABLE = (
    openai.APIConnectionError,
    openai.APITimeoutError,
    openai.RateLimitError,
    openai.InternalServerError,
)


@lru_cache(maxsize=1)
def get_gpt_client() -> OpenAI:
    return OpenAI(api_key=secrets.OPENAI_API_KEY)


@with_retry(attempts=3, initial_wait=2.0, backoff=2.0, retryable=_OPENAI_RETRYABLE)
def _openai_chat(**kwargs: Any):
    return get_gpt_client().chat.completions.create(**kwargs)


# ── Anthropic ─────────────────────────────────────────────────────────────────

_ANTHROPIC_RETRYABLE = (
    anthropic.APIConnectionError,
    anthropic.APITimeoutError,
    anthropic.RateLimitError,
    anthropic.InternalServerError,
)


@lru_cache(maxsize=1)
def get_anthropic_client() -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=secrets.ANTHROPIC_API_KEY)


@with_retry(attempts=3, initial_wait=2.0, backoff=2.0, retryable=_ANTHROPIC_RETRYABLE)
def _anthropic_inner(**kwargs: Any):
    return get_anthropic_client().messages.create(**kwargs)


# ── Gemini ────────────────────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def get_gemini_client() -> _google_genai.Client:
    return _google_genai.Client(api_key=secrets.GEMINI_API_KEY)


# ── Response adapter ──────────────────────────────────────────────────────────

class _Msg:
    __slots__ = ("content",)

    def __init__(self, text: str) -> None:
        self.content = text


class _Choice:
    __slots__ = ("message",)

    def __init__(self, text: str) -> None:
        self.message = _Msg(text)


class _Response:
    """Duck-type wrapper matching openai ChatCompletion so callers are provider-agnostic."""
    __slots__ = ("choices",)

    def __init__(self, text: str) -> None:
        self.choices = [_Choice(text)]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _split_system(messages: list[dict]) -> tuple[str, list[dict]]:
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    rest = [m for m in messages if m["role"] != "system"]
    return system, rest


# ── Dispatcher ────────────────────────────────────────────────────────────────

def chat_completion(**kwargs: Any):
    """Dispatch to the configured provider; pops `provider` from kwargs (default 'openai').

    Raises LLMClientError on any provider failure after retries.
    Writes a raw I/O log to logs/llm/ if configure_llm_logging() was called.
    """
    provider = kwargs.pop("provider", "openai")

    if provider == "openai":
        messages = kwargs.get("messages", [])
        model = kwargs.get("model", "unknown")
        log_params = {k: v for k, v in kwargs.items() if k != "messages"}
        try:
            resp = _openai_chat(**kwargs)
        except openai.OpenAIError as e:
            raise LLMClientError(str(e)) from e
        raw_text = resp.choices[0].message.content or ""
        _write_llm_log(model, log_params, messages, raw_text)
        return resp

    if provider == "claude":
        messages = kwargs.pop("messages")
        tool_schema = kwargs.pop("tool_schema", None)
        kwargs.pop("response_format", None)
        kwargs.pop("presence_penalty", None)
        model = kwargs.get("model", "unknown")
        log_params = dict(kwargs)
        system, rest = _split_system(messages)
        call_kw: dict[str, Any] = dict(system=system, messages=rest, **kwargs)

        if tool_schema is not None:
            call_kw["tools"] = [{
                "name": "output",
                "description": "Return the structured result.",
                "input_schema": tool_schema,
            }]
            call_kw["tool_choice"] = {"type": "tool", "name": "output"}
            try:
                raw = _anthropic_inner(**call_kw)
            except anthropic.APIError as e:
                raise LLMClientError(str(e)) from e
            raw_text = json.dumps(raw.content[0].input, ensure_ascii=False)
        else:
            # Fallback: assistant prefill forces a JSON opening brace.
            call_kw["messages"] = rest + [{"role": "assistant", "content": "{"}]
            try:
                raw = _anthropic_inner(**call_kw)
            except anthropic.APIError as e:
                raise LLMClientError(str(e)) from e
            raw_text = "{" + raw.content[0].text

        _write_llm_log(model, log_params, messages, raw_text)
        return _Response(raw_text)

    if provider == "gemini":
        messages = kwargs.pop("messages")
        model = kwargs.pop("model")
        temperature = kwargs.pop("temperature", 0.5)
        max_tokens = kwargs.pop("max_tokens", 1000)
        response_mime_type = kwargs.pop("response_mime_type", "application/json")
        response_schema    = kwargs.pop("response_schema", None)
        thinking_budget    = kwargs.pop("thinking_budget", 0)
        kwargs.pop("response_format", None)
        kwargs.pop("presence_penalty", None)
        log_params = {"temperature": temperature, "max_tokens": max_tokens,
                      "response_mime_type": response_mime_type, **kwargs}
        system, rest = _split_system(messages)
        contents = [{"role": m["role"], "parts": [{"text": m["content"]}]} for m in rest]
        config = _gt.GenerateContentConfig(
            system_instruction=system,
            temperature=temperature,
            max_output_tokens=max_tokens,
            response_mime_type=response_mime_type,
            response_schema=response_schema,
            automatic_function_calling=_gt.AutomaticFunctionCallingConfig(disable=True),
            thinking_config=_gt.ThinkingConfig(thinking_budget=thinking_budget),
        )
        try:
            raw = get_gemini_client().models.generate_content(
                model=model, contents=contents, config=config,
            )
        except Exception as e:
            raise LLMClientError(str(e)) from e
        if raw.candidates and raw.candidates[0].finish_reason is not None:
            if raw.candidates[0].finish_reason.name == "MAX_TOKENS":
                raise LLMClientError(
                    f"Gemini response truncated (MAX_TOKENS); increase max_tokens (current: {max_tokens})"
                )
        raw_text = raw.text
        _write_llm_log(model, log_params, messages, raw_text)
        return _Response(raw_text)

    raise ValueError(f"Unknown LLM provider: {provider}")