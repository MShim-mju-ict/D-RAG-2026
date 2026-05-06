"""Tests for module.io.file_finder — natural sort and extension filter."""
from __future__ import annotations

from pathlib import Path

import pytest

from module.io.file_finder import find_files_by_extension


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    for name in ["Q1.txt", "Q2.txt", "Q10.txt", "Q11.txt", "other.json", "Q3.txt"]:
        (tmp_path / name).write_text("")
    return tmp_path


def test_natural_sort(folder):
    names = [p.name for p in find_files_by_extension(folder, "txt")]
    assert names == ["Q1.txt", "Q2.txt", "Q3.txt", "Q10.txt", "Q11.txt"]


def test_filters_by_extension(folder):
    txts = find_files_by_extension(folder, "txt")
    assert all(p.suffix == ".txt" for p in txts)
    assert len(txts) == 5


def test_extension_with_dot_works_too(folder):
    a = find_files_by_extension(folder, "txt")
    b = find_files_by_extension(folder, ".txt")
    assert [p.name for p in a] == [p.name for p in b]


def test_missing_folder_returns_empty(tmp_path):
    assert find_files_by_extension(tmp_path / "nonexistent", "txt") == []


def test_unsorted_returns_iterdir_order(tmp_path):
    """sort=False just disables natural sort; relative order is filesystem-dependent."""
    for name in ["Q3.txt", "Q1.txt"]:
        (tmp_path / name).write_text("")
    result = find_files_by_extension(tmp_path, "txt", sort=False)
    assert len(result) == 2
