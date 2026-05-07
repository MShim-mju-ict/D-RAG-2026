"""Pipeline step 4: grade final_result/ files into evaluation/<config_str>/graded.xlsx.

Also writes a `prompts_used.json` snapshot inside the same folder so each
config's run is traceable to the prompt versions that produced it.
"""
from __future__ import annotations

import json
import logging

from config import paths
from config.run_config import RunConfig
from module.evaluation import grader

logger = logging.getLogger(__name__)


def run(config: RunConfig) -> None:
    workspace = paths.workspace_dir(config.subpath)
    final_folder = paths.final_result_dir(workspace, config.config_str)
    save_dir = paths.evaluation_run_dir(workspace, config.config_str)
    save_dir.mkdir(parents=True, exist_ok=True)

    logger.info("Evaluation: workspace=%s config=%s", workspace.name, config.config_str)

    graded_df = grader.compile_graded_results(final_folder, top_k=0)

    if graded_df.empty:
        logger.warning("No data compiled for %s; graded.xlsx not written", config.config_str)
    else:
        out_path = save_dir / "graded.xlsx"
        graded_df.to_excel(out_path, index=False)
        logger.info("Saved %s", out_path)

    _write_prompts_used(save_dir, config)


def _write_prompts_used(save_dir, config: RunConfig) -> None:
    from config.run_config import BaselineMode
    snapshot: dict = {"config_str": config.config_str}
    if config.index != BaselineMode.NONE:
        snapshot["metadata_prompt"] = config.metadata_prompt
    if config.query != BaselineMode.NONE:
        snapshot["query_prompt"] = config.query_prompt
    if config.result != BaselineMode.NONE:
        snapshot["rerank_prompt"] = config.rerank_prompt
    (save_dir / "prompts_used.json").write_text(
        json.dumps(snapshot, indent=2),
        encoding="utf-8",
    )
