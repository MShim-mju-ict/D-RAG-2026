"""Pipeline step 5: compute IR metrics from graded.xlsx, save calculated_metrics.xlsx."""
from __future__ import annotations

import logging

import pandas as pd

from config import paths, settings
from config.run_config import RunConfig
from module.evaluation import metrics

logger = logging.getLogger(__name__)


def run(config: RunConfig) -> None:
    workspace = paths.workspace_dir(config.subpath)
    target_folder = paths.evaluation_run_dir(workspace, config.config_str)
    graded_path = target_folder / "graded.xlsx"

    logger.info("Metrics: workspace=%s config=%s", workspace.name, config.config_str)

    if not graded_path.is_file():
        logger.error("Graded file not found: %s", graded_path)
        return

    graded_df = pd.read_excel(graded_path)
    r_cols = [c for c in graded_df.columns if c.startswith("R")]

    rows = []
    for _, row in graded_df.iterrows():
        graded = row[r_cols].tolist()
        per_query = metrics.calculate_metrics(
            graded,
            total_relevant=settings.EVAL_TOTAL_RELEVANT,
            k=settings.EVAL_TOP_K,
        )
        per_query["Query"] = row["Query"]
        rows.append(per_query)

    if not rows:
        logger.warning("No metrics calculated for %s", config.config_str)
        return

    metrics_df = pd.DataFrame(rows)
    cols = ["Query"] + [c for c in metrics_df.columns if c != "Query"]
    metrics_df = metrics_df[cols]

    average = metrics_df.drop(columns=["Query"]).mean().to_dict()
    average["Query"] = "Average"
    final_df = pd.concat([metrics_df, pd.DataFrame([average])], ignore_index=True)

    out_path = target_folder / "calculated_metrics.xlsx"
    final_df.to_excel(out_path, index=False)
    logger.info("Saved %s", out_path)
