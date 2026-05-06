"""LLM-driven re-ranking of ES search results.

Takes the original user query plus a search-result text dump, returns a
plain-text listing in the legacy format:  ID: ... Name: ... expl: ...
The downstream parser (`module.io.response_parser`) consumes that format.

Raises AugmentationError on any failure; caller falls back to copying the
raw search result.
"""
from __future__ import annotations

import json
import logging

import openai

from config.prompts import PromptSpec
from module.augmentation.exceptions import AugmentationError
from module.connection.llm_client import chat_completion

logger = logging.getLogger(__name__)


def rerank(user_query: str, search_result: str, prompt: PromptSpec) -> str:
    user_input = f"User Query:\n{user_query}\n\nCandidate Search Results:\n{search_result}"

    try:
        response = chat_completion(
            messages=[
                {"role": "system", "content": prompt.system_prompt},
                {"role": "user", "content": user_input},
            ],
            **prompt.params,
        )
    except openai.OpenAIError as e:
        raise AugmentationError(f"LLM call failed: {e}") from e

    raw = response.choices[0].message.content or ""
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as e:
        raise AugmentationError(f"LLM returned non-JSON: {e}") from e

    items = parsed.get("ranked_results", [])
    return "\n".join(_format_line(item) for item in items)


def _format_line(item: dict) -> str:
    return (
        f"ID: {item.get('id', 'Unknown')} "
        f"Name: {item.get('name', 'Unknown')} "
        f"expl: {item.get('explanation', '설명 없음')}"
    )
