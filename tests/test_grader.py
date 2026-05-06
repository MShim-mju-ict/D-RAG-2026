"""Tests for module.evaluation.grader.is_correct (the 1<NN>1XX rule)."""
from __future__ import annotations

import pytest

from module.evaluation.grader import is_correct


def test_matches_query_1():
    assert is_correct(101100, 1) == 1
    assert is_correct(101199, 1) == 1
    assert is_correct("101150", 1) == 1


def test_matches_query_with_padding():
    """Query 5 → expects 1051xx."""
    assert is_correct(105100, 5) == 1
    assert is_correct(105999, 5) == 0  # 4th digit must be '1'


def test_wrong_query_id():
    assert is_correct(101100, 2) == 0  # belongs to query 1


def test_wrong_first_digit():
    assert is_correct(201100, 1) == 0  # must start with '1'


def test_wrong_fourth_digit():
    assert is_correct(101200, 1) == 0  # 4th digit must be '1'


def test_wrong_length():
    assert is_correct(10110, 1) == 0   # 5 digits
    assert is_correct(1011000, 1) == 0  # 7 digits


@pytest.mark.parametrize("bad", [None, "abc", float("nan"), ""])
def test_invalid_inputs(bad):
    assert is_correct(bad, 1) == 0
