"""Excel → per-row Q<id>.txt files. Replaces legacy extract_queries_from_excel.py.

Excel format: no header. Column 0 = query ID, column 1 = query text.
Each row is written to `<workspace>/query/Q<id>.txt`.
"""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from config.paths import query_dir

logger = logging.getLogger(__name__)


def load_from_excel(workspace: Path, excel_path: Path, skip_header: bool = False) -> int:
    """Read `excel_path` and write one Q<id>.txt per row into `workspace/query/`.

    Returns the number of files successfully written.
    """
    if not excel_path.is_file():
        raise FileNotFoundError(f"Excel file not found: {excel_path}")

    target = query_dir(workspace)
    target.mkdir(parents=True, exist_ok=True)

    df = pd.read_excel(excel_path, header=None)
    if skip_header:
        df = df.iloc[1:].reset_index(drop=True)
    logger.info("Processing %d rows from %s", len(df), excel_path.name)

    written = 0
    for index, row in df.iterrows():
        if pd.isna(row[0]):
            logger.warning("Row %d: empty ID, skipping", index)
            continue

        query_id = str(row[0]).strip()
        text = "" if pd.isna(row[1]) else str(row[1])

        out_path = target / f"Q{query_id}.txt"
        out_path.write_text(text, encoding="utf-8")
        written += 1

    logger.info("Wrote %d query files to %s", written, target)
    return written
