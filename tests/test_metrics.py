"""Tests for module.evaluation.metrics. Pure math — no fixtures needed."""
from __future__ import annotations

import math

import pytest

from module.evaluation.metrics import calculate_idcg, calculate_metrics


def test_perfect_top1():
    m = calculate_metrics([1, 0, 0, 0, 0], total_relevant=3, k=5)
    assert m["RR"] == 1.0
    assert m["DCG"] == 1.0
    assert m["Accuracy"] == pytest.approx(0.2)
    assert m["Recall"] == pytest.approx(1 / 3)


def test_no_relevant_returned():
    m = calculate_metrics([0, 0, 0], total_relevant=3, k=5)
    assert m["RR"] == 0.0
    assert m["DCG"] == 0.0
    assert m["AP"] == 0.0
    assert m["nDCG"] == 0.0


def test_relevant_at_rank2():
    m = calculate_metrics([0, 1, 0], total_relevant=3, k=5)
    assert m["RR"] == 0.5
    assert m["DCG"] == pytest.approx(1 / math.log2(3))


def test_known_case_1_0_1():
    """Hand-checked: results=[1,0,1], rel=3, k=5."""
    m = calculate_metrics([1, 0, 1], total_relevant=3, k=5)
    assert m["Accuracy"] == pytest.approx(2 / 3)
    assert m["Recall"] == pytest.approx(2 / 3)
    assert m["F1"] == pytest.approx(2 / 3)
    assert m["RR"] == 1.0
    assert m["DCG"] == pytest.approx(1.0 + 1 / math.log2(4))
    assert m["AP"] == pytest.approx((1.0 + 2 / 3) / 3)
    expected_ndcg = m["DCG"] / calculate_idcg(3, 5)
    assert m["nDCG"] == pytest.approx(expected_ndcg)


def test_invalid_grades_filtered():
    """NaN/None/strings should be filtered out before truncation."""
    m = calculate_metrics([1, None, "x", 0, 1], total_relevant=3, k=5)
    # Valid sequence is [1, 0, 1]; metrics match the known_case
    assert m["Accuracy"] == pytest.approx(2 / 3)
    assert m["DCG"] == pytest.approx(1.0 + 1 / math.log2(4))


def test_idcg_caps_at_k():
    """If total_relevant > k, IDCG only sums up to k positions."""
    assert calculate_idcg(10, 3) == calculate_idcg(3, 3)


def test_idcg_caps_at_total_relevant():
    """If k > total_relevant, IDCG only sums total_relevant terms."""
    assert calculate_idcg(2, 5) == pytest.approx(1.0 + 1 / math.log2(3))


def test_idcg_zero_when_no_relevant():
    assert calculate_idcg(0, 5) == 0.0
