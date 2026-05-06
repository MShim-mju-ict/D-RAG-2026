"""Grade search results against the dataset's ID-encoded ground truth.

Rule: a 6-digit doc ID is "correct" for query N when:
  - digit 1 == '1'
  - digits 2-3 == zero-padded N
  - digit 4 == '1'
The xlsx files in `final_result/` are read in order, IDs extracted, and
each is graded 0/1 to produce a `graded.xlsx` ready for metric calculation.
"""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from module.io.file_finder import find_files_by_extension

logger = logging.getLogger(__name__)


def is_correct(result_id, query_id: int) -> int:
    """Return 1 if `result_id` matches the ID-encoding rule for `query_id`, else 0."""
    try:
        rid = str(int(result_id))
    except (ValueError, TypeError):
        return 0
    if len(rid) != 6:
        return 0

    expected_prefix = f"1{query_id:02d}1"
    return 1 if rid[:4] == expected_prefix else 0


def compile_graded_results(final_result_folder: Path, top_k: int = 0) -> pd.DataFrame:
    """Read every xlsx in the folder, grade IDs, return a DataFrame.

    `top_k=0` means "use as many rows as the longest file has" (zero-padded).
    Otherwise each file is truncated/padded to exactly `top_k` rows.
    """
    if not final_result_folder.is_dir():
        logger.error("Folder not found: %s", final_result_folder)
        return pd.DataFrame()

    files = [
        p for p in find_files_by_extension(final_result_folder, "xlsx")
        if not p.name.startswith("~$")
    ]
    if not files:
        return pd.DataFrame()

    k = top_k if top_k > 0 else _max_row_count(files)

    rows = [_grade_file(p, k) for p in files]
    rows = [r for r in rows if r is not None]

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows)
    df = df.sort_values("Query").reset_index(drop=True)

    cols = (
        ["Query"]
        + [f"ID{i + 1}" for i in range(k)]
        + [f"R{i + 1}" for i in range(k)]
    )
    return df[[c for c in cols if c in df.columns]]


def _max_row_count(files: list[Path]) -> int:
    most = 0
    for p in files:
        try:
            most = max(most, len(pd.read_excel(p)))
        except Exception:
            pass
    return most


def _grade_file(path: Path, k: int) -> dict | None:
    try:
        numeric = "".join(filter(str.isdigit, path.stem))
        query_id = int(numeric) if numeric else 0

        df = pd.read_excel(path, nrows=k if k > 0 else None)
        ids = df.iloc[:, 0].tolist() if not df.empty else []

        ids = (ids + [None] * k)[:k]

        row: dict = {"Query": query_id}
        for i, doc_id in enumerate(ids):
            row[f"ID{i + 1}"] = doc_id
            row[f"R{i + 1}"] = is_correct(doc_id, query_id)
        return row
    except Exception as e:
        logger.error("Failed grading %s: %s", path.name, e)
        return None
