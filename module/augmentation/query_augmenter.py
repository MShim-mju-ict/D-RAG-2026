"""LLM-driven query keyword augmentation.

Reads a multi-line user query (one keyword per line), expands each line into
admin/synonym terms, and returns a string with the same number of lines —
each line a comma-joined list starting with the original keyword.

Raises AugmentationError on any failure; the caller falls back to the
original query text.
"""
from __future__ import annotations

import json
import logging

import openai

from config.prompts import PromptSpec
from module.augmentation.exceptions import AugmentationError
from module.connection.llm_client import chat_completion

logger = logging.getLogger(__name__)


def augment_query(user_input: str, prompt: PromptSpec) -> str:
    try:
        response = chat_completion(
            messages=[
                {"role": "system", "content": prompt.system_prompt},
                {"role": "user", "content": _user_message(user_input)},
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

    return "\n".join(", ".join(expanded) for expanded in parsed.values())


def _user_message(user_input: str) -> str:
    return f"다음 키워드 목록을 줄 단위로 분리하여 분석하고 증강하세요:\n{user_input}"
