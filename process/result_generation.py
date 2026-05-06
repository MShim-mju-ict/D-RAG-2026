"""Pipeline step 3: execute saved ES queries; optionally LLM-rerank the results.

Per `RunConfig.result` (BaselineMode):
  NONE     - copy raw search results to final_result/<config_str>/ (skip rerank)
  CACHED   - leave existing final_result/<config_str>/ in place; raises if empty
  GENERATE - call the LLM to rerank, write final_result/<config_str>/<id>.{txt,xlsx}

If rerank fails for a query, the raw search result is copied to final
instead of producing an empty file.
"""
from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path

from config import paths, prompts, settings
from config.run_config import BaselineMode, RunConfig
from module.augmentation import result_reranker
from module.augmentation.exceptions import AugmentationError
from module.io.file_finder import find_files_by_extension
from module.io.response_parser import parse_result_to_excel
from module.search import search_executor

logger = logging.getLogger(__name__)


def run(config: RunConfig) -> None:
    workspace = paths.workspace_dir(config.subpath)
    search_query_folder = paths.search_query_dir(workspace, config.config_str)
    query_folder = paths.query_dir(workspace)
    raw_folder = paths.search_result_dir(workspace, config.config_str)
    final_folder = paths.final_result_dir(workspace, config.config_str)
    index_name = settings.ES_INDEX_NAME

    logger.info(
        "Result generation: workspace=%s baseline=%s prompt=%s",
        workspace.name, config.result.name, config.rerank_prompt,
    )

    if config.result == BaselineMode.CACHED:
        if not final_folder.is_dir() or not any(final_folder.glob("*.xlsx")):
            raise FileNotFoundError(
                f"CACHED mode requires {final_folder} to be populated; "
                f"run with NONE or GENERATE first."
            )
        logger.info("CACHED mode — using existing %s", final_folder)
        return

    if not search_query_folder.is_dir():
        raise FileNotFoundError(f"Search-query folder not found: {search_query_folder}")

    final_folder.mkdir(parents=True, exist_ok=True)

    prompt = (
        prompts.load_prompt("rerank", config.rerank_prompt)
        if config.result == BaselineMode.GENERATE
        else None
    )

    for query_file in find_files_by_extension(search_query_folder, "json"):
        query_id = query_file.stem
        try:
            query = json.loads(query_file.read_text(encoding="utf-8"))
            search_executor.execute_and_save(index_name, query, query_id, raw_folder)

            if config.result == BaselineMode.NONE:
                _copy_raw_to_final(raw_folder, final_folder, query_id)
            else:
                _rerank_and_save(
                    raw_folder, final_folder, query_folder, query_id, prompt,
                )
        except Exception as e:
            logger.error("Failed processing %s: %s", query_file.name, e)


def _copy_raw_to_final(raw_folder: Path, final_folder: Path, query_id: str) -> None:
    src = raw_folder / f"{query_id}.xlsx"
    if not src.is_file():
        logger.warning("Raw result missing for %s", query_id)
        return
    shutil.copy(src, final_folder / f"{query_id}.xlsx")


def _rerank_and_save(
    raw_folder: Path,
    final_folder: Path,
    query_folder: Path,
    query_id: str,
    prompt,
) -> None:
    user_query = (query_folder / f"{query_id}.txt").read_text(encoding="utf-8")
    raw_dump = (raw_folder / f"{query_id}.txt").read_text(encoding="utf-8")

    try:
        reranked = result_reranker.rerank(user_query, raw_dump, prompt)
    except AugmentationError as e:
        logger.warning("Rerank failed for %s; copying raw result: %s", query_id, e)
        _copy_raw_to_final(raw_folder, final_folder, query_id)
        return

    (final_folder / f"{query_id}.txt").write_text(reranked, encoding="utf-8")
    parse_result_to_excel(reranked, final_folder, query_id)
