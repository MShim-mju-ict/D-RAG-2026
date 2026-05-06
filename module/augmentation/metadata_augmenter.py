"""LLM-driven metadata keyword augmentation.

Public API:
  - augment_document(data, prompt) -> data_with_augmeta

Raises AugmentationError on any failure (provider error after retries,
malformed LLM output) — caller decides the fallback.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

import openai

from config.prompts import PromptSpec
from module.augmentation.exceptions import AugmentationError
from module.connection.llm_client import chat_completion

logger = logging.getLogger(__name__)

_FIELDS_TO_EXTRACT = ("name", "alternateName", "description", "keywords")


def augment_document(data: dict[str, Any], prompt: PromptSpec) -> dict[str, Any]:
    """Return a copy of `data` with an `augmeta` field of cleaned, deduped keywords."""
    extracted = {k: data[k] for k in _FIELDS_TO_EXTRACT if k in data}
    user_input = json.dumps(extracted, ensure_ascii=False)

    keywords_str = _augment_keywords(user_input, prompt)
    data["augmeta"] = _clean_and_dedupe(keywords_str)
    return data


def _augment_keywords(user_input: str, prompt: PromptSpec) -> str:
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

    return ", ".join(parsed.get("keywords", []))


def _user_message(raw_metadata_json: str) -> str:
    return (
        "다음 데이터셋 메타데이터를 분석하고, 시스템 규칙에 따라 최적화된 검색 키워드를 생성하세요.\n\n"
        f"[Raw Metadata]\n{raw_metadata_json}"
    )


def _clean_and_dedupe(keywords_str: str) -> list[str]:
    cleaned = re.sub(r'[\"\\/\n\[\]\,]', " ", keywords_str)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return []
    return list(dict.fromkeys(cleaned.split(" ")))