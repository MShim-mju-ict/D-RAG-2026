"""Pipeline step 1: build the Elasticsearch index from JSON documents.

Per `RunConfig.index` (BaselineMode):
  NONE     - index the original JSON as-is
  CACHED   - prefer meta-aug/<prompt>/<file>.json; fall back to original if missing
  GENERATE - call the LLM to augment, save to meta-aug/<prompt>/, then index

If augmentation fails (provider error, malformed output), the document is
indexed without augmentation rather than skipped.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from config import paths, prompts, settings
from config.run_config import BaselineMode, RunConfig
from module.augmentation import metadata_augmenter
from module.augmentation.exceptions import AugmentationError
from module.index import elastic_index
from module.io.file_finder import find_files_by_extension

logger = logging.getLogger(__name__)


def run(config: RunConfig) -> None:
    workspace = paths.workspace_dir(config.subpath)
    json_folder = paths.json_dir(workspace)
    meta_aug_folder = paths.meta_aug_dir(workspace, config.metadata_prompt)
    index_name = settings.ES_INDEX_NAME

    logger.info(
        "Index creation: workspace=%s baseline=%s prompt=%s",
        workspace.name, config.index.name, config.metadata_prompt,
    )

    if not json_folder.is_dir():
        raise FileNotFoundError(f"Input folder not found: {json_folder}")

    elastic_index.setup_index(index_name, recreate=True)

    prompt = (
        prompts.load_prompt("metadata", config.metadata_prompt)
        if config.index == BaselineMode.GENERATE
        else None
    )

    for file_path in find_files_by_extension(json_folder, "json"):
        try:
            data = _load_doc_for_indexing(file_path, meta_aug_folder, config.index, prompt)
            elastic_index.index_document(index_name, file_path.stem, data)
        except Exception as e:
            logger.error("Failed processing %s: %s", file_path.name, e)

    elastic_index.refresh_index(index_name)


def _load_doc_for_indexing(
    file_path: Path,
    meta_aug_folder: Path,
    mode: BaselineMode,
    prompt,
) -> dict:
    if mode == BaselineMode.CACHED:
        cached = meta_aug_folder / file_path.name
        if cached.is_file():
            return json.loads(cached.read_text(encoding="utf-8"))
        logger.warning("No cached aug for %s; using original", file_path.name)
        return json.loads(file_path.read_text(encoding="utf-8"))

    data = json.loads(file_path.read_text(encoding="utf-8"))

    if mode == BaselineMode.GENERATE:
        try:
            augmented = metadata_augmenter.augment_document(data, prompt)
        except AugmentationError as e:
            logger.warning("Augmentation skipped for %s; indexing original: %s", file_path.name, e)
            return data
        out_path = meta_aug_folder / file_path.name
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(augmented, ensure_ascii=False, indent=4),
            encoding="utf-8",
        )
        return augmented

    return data
