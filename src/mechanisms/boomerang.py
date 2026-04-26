from __future__ import annotations


def update_priority(*, prev_priority: float, gamma: float, scored_signal: float) -> float:
    return max(0.0, gamma * prev_priority + scored_signal)

