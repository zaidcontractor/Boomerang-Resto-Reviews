from __future__ import annotations

from dataclasses import dataclass
from random import Random


@dataclass(frozen=True)
class SyntheticWorld:
    restaurant_quality: list[float]
    peak_capacity: list[int]
    popularity_weight: list[float]


def build_world(
    *,
    n_restaurants: int,
    rng: Random,
    capacity_multiplier: float = 1.0,
) -> SyntheticWorld:
    quality = [max(0.05, min(0.95, rng.betavariate(2.0, 2.0))) for _ in range(n_restaurants)]
    popularity = [max(0.01, min(1.0, q + rng.uniform(-0.2, 0.2))) for q in quality]
    capacity = [max(2, int((4 + 8 * p) * capacity_multiplier)) for p in popularity]
    return SyntheticWorld(
        restaurant_quality=quality,
        peak_capacity=capacity,
        popularity_weight=popularity,
    )

