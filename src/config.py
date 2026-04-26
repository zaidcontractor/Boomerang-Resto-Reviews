from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class SimulationConfig:
    n_diners: int = 600
    n_restaurants: int = 80
    n_periods: int = 120
    review_cost: float = 0.05
    review_prob_base: float = 0.55
    gamma: float = 0.95
    pi0: float = 1.0
    choice_temperature: float = 0.35
    taste_weight: float = 0.25
    signal_noise_sigma: float = 0.08
    prediction_noise_sigma: float = 0.07
    prior_misspec_delta: float = 0.0
    recency_alpha: float = 0.2
    capacity_multiplier: float = 1.0
    boomerang_review_incentive_strength: float = 0.04
    boomerang_score_weight_scale: float = 0.8
    boomerang_congestion_penalty: float = 0.35
    boomerang_trust_decay: float = 0.98
    boomerang_trust_step: float = 0.05
    boomerang_confidence_decay: float = 0.97
    boomerang_confidence_step: float = 0.03


def default_seed_list(count: int) -> list[int]:
    return list(range(1, count + 1))


def config_hash(cfg: SimulationConfig) -> str:
    payload = json.dumps(asdict(cfg), sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

