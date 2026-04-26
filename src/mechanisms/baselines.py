from __future__ import annotations


def mean_binary_score(reports: list[int]) -> float:
    if not reports:
        return 0.5
    return sum(reports) / len(reports)


def recency_weighted_binary_score(reports: list[int], decay: float = 0.95) -> float:
    if not reports:
        return 0.5
    weights = [decay ** i for i in range(len(reports) - 1, -1, -1)]
    weighted_sum = sum(r * w for r, w in zip(reports, weights))
    total_weight = sum(weights)
    return weighted_sum / total_weight if total_weight > 0 else 0.5

