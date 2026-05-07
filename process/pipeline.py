"""Top-level pipeline orchestration.

  - run_all(config)              single full pipeline run (5 steps)
  - run_experiment_grid(subpath) the legacy 33-run grid + compound
  - run_custom(subpath, configs) user-specified batch + compound
  - compound_results(subpath)    aggregate Average rows across all configs
"""
from __future__ import annotations

import logging
from typing import Iterable

import pandas as pd

from config import paths
from config.run_config import BaselineMode, QueryType, RunConfig
from module.connection.llm_client import configure_llm_logging
from process import (
    evaluation,
    index_creation,
    metrics,
    query_creation,
    result_generation,
)

logger = logging.getLogger(__name__)


def run_all(config: RunConfig) -> None:
    """Run all 5 pipeline steps for a single RunConfig. Aborts on the first failure."""
    workspace = paths.workspace_dir(config.subpath)
    configure_llm_logging(paths.llm_log_dir(workspace))
    logger.info(
        "=== Pipeline start: subpath=%s config=%s ===",
        config.subpath, config.config_str,
    )

    steps = (
        ("Index creation",     lambda: index_creation.run(config)),
        ("Query creation",     lambda: query_creation.run(config)),
        ("Result generation",  lambda: result_generation.run(config)),
        ("Evaluation",         lambda: evaluation.run(config)),
        ("Metrics",            lambda: metrics.run(config)),
    )

    for label, step in steps:
        logger.info(">>> %s", label)
        try:
            step()
        except Exception as e:
            logger.error("!!! %s failed: %s", label, e)
            return

    logger.info("=== Pipeline complete: %s ===", config.config_str)


def run_experiment_grid(subpath: str) -> None:
    """Replicate the legacy `run_all_process.__main__` experiment design.

    Step 1: prime the cache with (GENERATE, GENERATE, NONE) using EXACT query type.
    Step 2: for each of 4 query types, run 8 baseline permutations using cached augs.
    Step 3: compound the 33 result sets into one comparison spreadsheet.
    """
    logger.info("=== Initial augmentation (GENERATE/GENERATE/NONE, EXACT) ===")
    run_all(RunConfig(
        index=BaselineMode.GENERATE, query=BaselineMode.GENERATE, result=BaselineMode.NONE,
        query_type=QueryType.EXACT, subpath=subpath,
    ))

    logger.info("=== Permutation grid (4 query types × 8 baselines) ===")
    permutations = (
        (BaselineMode.NONE,   BaselineMode.NONE,   BaselineMode.NONE),
        (BaselineMode.NONE,   BaselineMode.NONE,   BaselineMode.GENERATE),
        (BaselineMode.CACHED, BaselineMode.NONE,   BaselineMode.NONE),
        (BaselineMode.CACHED, BaselineMode.NONE,   BaselineMode.GENERATE),
        (BaselineMode.NONE,   BaselineMode.CACHED, BaselineMode.NONE),
        (BaselineMode.NONE,   BaselineMode.CACHED, BaselineMode.GENERATE),
        (BaselineMode.CACHED, BaselineMode.CACHED, BaselineMode.NONE),
        (BaselineMode.CACHED, BaselineMode.CACHED, BaselineMode.GENERATE),
    )

    for qt in QueryType:
        for idx, qry, res in permutations:
            run_all(RunConfig(
                index=idx, query=qry, result=res,
                query_type=qt, subpath=subpath,
            ))

    compound_results(subpath)


def run_custom(subpath: str, configs: Iterable[RunConfig]) -> None:
    """Run a user-specified batch of RunConfigs, then compound results."""
    cfgs = list(configs)
    logger.info("=== Custom batch: %d run(s) on subpath=%s ===", len(cfgs), subpath)
    for cfg in cfgs:
        run_all(cfg)
    compound_results(subpath)


def compound_results(subpath: str) -> None:
    """Aggregate the Average row from every evaluation/<config_str>/calculated_metrics.xlsx."""
    workspace = paths.workspace_dir(subpath)
    evaluation_root = paths.evaluation_dir(workspace)

    if not evaluation_root.is_dir():
        logger.error("Evaluation root not found: %s", evaluation_root)
        return

    rows = []
    for config_dir in evaluation_root.iterdir():
        if not config_dir.is_dir():
            continue
        metrics_file = config_dir / "calculated_metrics.xlsx"
        if not metrics_file.is_file():
            continue
        try:
            df = pd.read_excel(metrics_file)
            avg = df[df["Query"] == "Average"]
            if avg.empty:
                logger.warning("No Average row in %s", metrics_file)
                continue
            row = avg.iloc[0].to_dict()
            row.pop("Query", None)
            row["Config"] = config_dir.name
            rows.append(row)
        except Exception as e:
            logger.error("Failed reading %s: %s", metrics_file, e)

    if not rows:
        logger.warning("No data to compound under %s", evaluation_root)
        return

    final_df = pd.DataFrame(rows)
    final_df["_suffix"] = final_df["Config"].apply(lambda x: x[3:] if len(x) > 3 else "")
    final_df["_prefix"] = final_df["Config"].apply(lambda x: x[:3] if len(x) >= 3 else x)
    final_df = final_df.sort_values(by=["_suffix", "_prefix"]).drop(columns=["_suffix", "_prefix"])

    cols = ["Config"] + [c for c in final_df.columns if c != "Config"]
    final_df = final_df[cols]

    overall = final_df.drop(columns=["Config"]).mean().to_dict()
    overall["Config"] = "Total Average"
    final_df = pd.concat([final_df, pd.DataFrame([overall])], ignore_index=True)

    out_path = evaluation_root / "compounded_results.xlsx"
    final_df.to_excel(out_path, index=False)
    logger.info("Saved compounded results: %s", out_path)