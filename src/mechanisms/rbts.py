from __future__ import annotations


def quadratic_score(y: float, outcome: int) -> float:
    y = min(1.0, max(0.0, y))
    if outcome == 1:
        return 2.0 * y - y * y
    return 1.0 - y * y


def rbts_iscore(shadow_y: float, own_y: float, peer_outcome: int) -> float:
    return quadratic_score(shadow_y, peer_outcome) + quadratic_score(own_y, peer_outcome)

