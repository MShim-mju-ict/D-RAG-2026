"""Pipeline step 2: build ES bool-queries from user query text files.

Per `RunConfig.query` (BaselineMode):
  NONE     - use the raw user query text
  CACHED   - prefer query-aug/<prompt>/<file>.txt; fall back to original if missing
  GENERATE - call the LLM to expand keywords, save to query-aug/<prompt>/, then build

Outputs land in `search-query/<config_str>/` so concurrent or sequential
runs of different configs don't clobber each other.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from config import paths, prompts
from config.run_config import BaselineMode, RunConfig
from module.augmentation import query_augmenter
from module.augmentation.exceptions import AugmentationError
from module.io.file_finder import find_files_by_extension
from module.search import query_builder

logger = logging.getLogger(__name__)


def run(config: RunConfig) -> None:
    workspace = paths.workspace_dir(config.subpath)
    query_folder = paths.query_dir(workspace)
    aug_folder = paths.query_aug_dir(workspace, config.query_prompt)
    out_folder = paths.search_query_dir(workspace, config.config_str)

    logger.info(
        "Query creation: workspace=%s baseline=%s type=%s prompt=%s",
        workspace.name, config.query.name, config.query_type.value, config.query_prompt,
    )

    if not query_folder.is_dir():
        raise FileNotFoundError(f"Input folder not found: {query_folder}")

    out_folder.mkdir(parents=True, exist_ok=True)

    prompt = (
        prompts.load_prompt("query", config.query_prompt)
        if config.query == BaselineMode.GENERATE
        else None
    )

    for file_path in find_files_by_extension(query_folder, "txt"):
        try:
            text = _load_query_text(file_path, aug_folder, config.query, prompt)
            es_query = query_builder.build_query(text, config.query_type)

            out_path = out_folder / f"{file_path.stem}.json"
            out_path.write_text(
                json.dumps(es_query, ensure_ascii=False, indent=4),
                encoding="utf-8",
            )
        except Exception as e:
            logger.error("Failed processing %s: %s", file_path.name, e)


def _load_query_text(
    file_path: Path,
    aug_folder: Path,
    mode: BaselineMode,
    prompt,
) -> str:
    if mode == BaselineMode.CACHED:
        cached = aug_folder / file_path.name
        if cached.is_file():
            return cached.read_text(encoding="utf-8")
        logger.warning("No cached aug for %s; using original", file_path.name)
        return file_path.read_text(encoding="utf-8")

    original = file_path.read_text(encoding="utf-8")

    if mode == BaselineMode.GENERATE:
        try:
            augmented = query_augmenter.augment_query(original, prompt)
        except AugmentationError as e:
            logger.warning("Augmentation skipped for %s; using original: %s", file_path.name, e)
            return original
        aug_folder.mkdir(parents=True, exist_ok=True)
        (aug_folder / file_path.name).write_text(augmented, encoding="utf-8")
        return augmented

    return original
