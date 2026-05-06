"""Discover files by extension within a folder, with optional natural sort."""
from __future__ import annotations

import re
from pathlib import Path


def find_files_by_extension(folder: Path, ext: str, sort: bool = True) -> list[Path]:
    """Return absolute paths of files in `folder` matching `ext`.

    Sorting is "natural": files are ordered by the first integer found in
    their name, so Q1, Q2, Q10 sort correctly (rather than Q1, Q10, Q2).
    """
    if not ext.startswith("."):
        ext = "." + ext

    if not folder.exists():
        return []

    matches = [p.resolve() for p in folder.iterdir() if p.is_file() and p.suffix == ext]

    if sort:
        matches.sort(key=_natural_sort_key)

    return matches


def _natural_sort_key(p: Path) -> tuple[int, str]:
    nums = re.findall(r"\d+", p.name)
    primary = int(nums[0]) if nums else -1
    return (primary, p.name)
