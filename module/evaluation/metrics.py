"""IR metrics for a single graded query: Precision, Recall, F1, RR, DCG, AP, nDCG."""
from __future__ import annotations

import math
from typing import Any


def calculate_metrics(
    graded_results: list[Any],
    total_relevant: int,
    k: int,
) -> dict[str, float]:
    """Compute all per-query IR metrics. Includes nDCG (DCG / IDCG)."""
    valid = [r for r in graded_results if r in (0, 1)]
    results = valid[:k]

    relevant_retrieved = sum(results)
    num_retrieved = len(results)

    precision = relevant_retrieved / num_retrieved if num_retrieved > 0 else 0.0
    recall = relevant_retrieved / total_relevant if total_relevant > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

    rr = 0.0
    for i, grade in enumerate(results):
        if grade == 1:
            rr = 1 / (i + 1)
            break

    dcg = sum(grade / math.log2(i + 2) for i, grade in enumerate(results))

    sum_precision = 0.0
    running = 0
    for i, grade in enumerate(results):
        if grade == 1:
            running += 1
            sum_precision += running / (i + 1)
    ap = sum_precision / total_relevant if total_relevant > 0 else 0.0

    idcg = calculate_idcg(total_relevant, k)
    ndcg = dcg / idcg if idcg > 0 else 0.0

    return {
        "Accuracy": precision,
        "Recall": recall,
        "F1": f1,
        "RR": rr,
        "DCG": dcg,
        "AP": ap,
        "nDCG": ndcg,
    }


def calculate_idcg(total_relevant: int, k: int) -> float:
    """Ideal DCG: all relevant items packed at the top."""
    return sum(1 / math.log2(i + 2) for i in range(min(total_relevant, k)))
