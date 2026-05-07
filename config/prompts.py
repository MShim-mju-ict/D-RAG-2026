"""Prompt registry. Loads prompt bundles from `data/prompts/<task>/<version>.{txt,params.json}`.

Each prompt is a 2-file bundle:
  - <version>.txt           the system prompt
  - <version>.params.json   LLM call parameters (model, temperature, max_tokens, ...)
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from config.paths import PROMPTS_DIR

PromptTask = Literal["metadata", "query", "rerank"]


@dataclass(frozen=True)
class PromptSpec:
    task: PromptTask
    version: str
    system_prompt: str
    params: dict[str, Any]


def _text_path(task: PromptTask, version: str) -> Path:
    return PROMPTS_DIR / task / f"{version}.txt"


def _params_path(task: PromptTask, version: str) -> Path:
    return PROMPTS_DIR / task / f"{version}.params.json"


def load_prompt(task: PromptTask, version: str) -> PromptSpec:
    params_path = _params_path(task, version)
    if not params_path.is_file():
        raise FileNotFoundError(f"Prompt params not found: {params_path}")

    params = json.loads(params_path.read_text(encoding="utf-8"))
    text_version = params.pop("text_ref", version)
    text_path = _text_path(task, text_version)

    if not text_path.is_file():
        raise FileNotFoundError(f"Prompt text not found: {text_path}")

    return PromptSpec(
        task=task,
        version=version,
        system_prompt=text_path.read_text(encoding="utf-8"),
        params=params,
    )


def list_prompts(task: PromptTask) -> list[str]:
    task_dir = PROMPTS_DIR / task
    if not task_dir.is_dir():
        return []
    return sorted(p.stem for p in task_dir.glob("*.txt"))
