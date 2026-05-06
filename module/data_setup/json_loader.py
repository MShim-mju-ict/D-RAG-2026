"""Excel → per-row JSON files. Replaces legacy extract_json_from_excel.py.

Excel format: no header. Column 0 = document ID, column 1 = JSON content (string).
Each row is written to `<workspace>/json/<id>.json`.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from config.paths import json_dir

logger = logging.getLogger(__name__)


def load_from_excel(workspace: Path, excel_path: Path, skip_header: bool = True) -> int:
    """Read `excel_path` and write one JSON file per row into `workspace/json/`.

    Returns the number of files successfully written.
    """
    if not excel_path.is_file():
        raise FileNotFoundError(f"Excel file not found: {excel_path}")

    target = json_dir(workspace)
    target.mkdir(parents=True, exist_ok=True)

    df = pd.read_excel(excel_path, header=None)
    if skip_header:
        df = df.iloc[1:].reset_index(drop=True)
    logger.info("Processing %d rows from %s", len(df), excel_path.name)

    written = 0
    for index, row in df.iterrows():
        file_id = str(row[0]).strip() if pd.notna(row[0]) else ""
        if not file_id:
            logger.warning("Row %d: empty ID, skipping", index)
            continue

        try:
            data = _parse_json_cell(row[1])
        except json.JSONDecodeError as e:
            logger.error("Row %d (ID=%s): JSON parse failed: %s", index, file_id, e)
            continue

        out_path = target / f"{file_id}.json"
        out_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=4),
            encoding="utf-8",
        )
        written += 1

    logger.info("Wrote %d JSON files to %s", written, target)
    return written


def _parse_json_cell(cell: Any) -> Any:
    """Parse a JSON string cell, with a control-character cleanup fallback."""
    if not isinstance(cell, str):
        return cell

    try:
        return json.loads(cell, strict=False)
    except json.JSONDecodeError:
        cleaned = "".join(c for c in cell if c >= " " or c in "\n\r\t")
        return json.loads(cleaned, strict=False)
