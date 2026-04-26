from __future__ import annotations

import math
from random import Random
from typing import Any

from src.config import SimulationConfig
from src.env import build_world
from src.mechanisms.boomerang import update_priority
from src.mechanisms.rbts import rbts_iscore


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _sample_restaurant(
    *,
    rng: Random,
    scores: list[float],
    diner_taste: list[float],
    temperature: float,
    taste_weight: float,
) -> int:
    logits = []
    for idx, score in enumerate(scores):
        utility_est = score + taste_weight * (diner_taste[idx] - 0.5)
        logits.append(utility_est / max(temperature, 1e-4))
    max_logit = max(logits)
    exp_vals = [math.exp(l - max_logit) for l in logits]
    total = sum(exp_vals)
    draw = rng.random() * total
    running = 0.0
    for ridx, val in enumerate(exp_vals):
        running += val
        if draw <= running:
            return ridx
    return len(scores) - 1


def _score_review_pool(pool: list[dict[str, Any]], rng: Random) -> list[tuple[int, float, int]]:
    if len(pool) < 3:
        return []
    scored: list[tuple[int, float, int]] = []
    for idx, review in enumerate(pool):
        candidate_indices = [j for j in range(len(pool)) if j != idx]
        ref_idx, peer_idx = rng.sample(candidate_indices, k=2)
        ref = pool[ref_idx]
        peer = pool[peer_idx]

        ref_y = float(ref["y"])
        own_y = float(review["y"])
        x_report = int(review["x"])
        peer_outcome = int(peer["x"])
        delta = min(ref_y, 1.0 - ref_y)
        shadow = ref_y + delta if x_report == 1 else ref_y - delta
        score = rbts_iscore(shadow, own_y, peer_outcome)
        scored.append(
            (
                int(review["diner_id"]),
                _clamp(score, 0.0, 2.0),
                int(review["period"]),
            )
        )
    return scored


def run_single_simulation(
    *,
    mechanism: str,
    scenario: str,
    seed: int,
    sim_cfg: SimulationConfig,
    attacker_share: float = 0.0,
) -> list[dict[str, float | int | str]]:
    rng = Random(seed)
    world = build_world(
        n_restaurants=sim_cfg.n_restaurants,
        rng=rng,
        capacity_multiplier=sim_cfg.capacity_multiplier,
    )

    restaurant_scores = [0.5 for _ in range(sim_cfg.n_restaurants)]
    restaurant_report_count = [0.0 for _ in range(sim_cfg.n_restaurants)]
    diner_tastes = [
        [rng.random() for _ in range(sim_cfg.n_restaurants)] for _ in range(sim_cfg.n_diners)
    ]
    diner_signal_shift = [rng.gauss(0.0, sim_cfg.signal_noise_sigma) for _ in range(sim_cfg.n_diners)]
    diner_priority = [sim_cfg.pi0 for _ in range(sim_cfg.n_diners)]
    diner_trust = [1.0 for _ in range(sim_cfg.n_diners)]
    diner_confidence = [1.0 for _ in range(sim_cfg.n_diners)]
    pending_reviews: list[dict[str, Any]] = []
    n_attackers = int(sim_cfg.n_diners * max(0.0, min(1.0, attacker_share)))
    attacker_ids = set(rng.sample(range(sim_cfg.n_diners), k=n_attackers)) if n_attackers > 0 else set()
    target_restaurant = max(range(sim_cfg.n_restaurants), key=lambda r: world.popularity_weight[r])
    competitor_restaurant = min(range(sim_cfg.n_restaurants), key=lambda r: world.popularity_weight[r])
    attack_warmup_periods = 10
    quality_sorted = sorted(
        enumerate(world.restaurant_quality),
        key=lambda x: x[1],
    )
    restaurant_bucket = [0 for _ in range(sim_cfg.n_restaurants)]
    for rank, (ridx, _) in enumerate(quality_sorted):
        bucket = min(2, int(3 * rank / max(1, sim_cfg.n_restaurants)))
        restaurant_bucket[ridx] = bucket
    prev_demand = [max(1, c) for c in world.peak_capacity]

    scenario_penalty = {
        "clean": 0.00,
        "attacks": 0.04,
        "misspecified_prior": 0.02,
    }.get(scenario, 0.01)

    period_rows: list[dict[str, float | int | str]] = []
    for period in range(1, sim_cfg.n_periods + 1):
        requests_by_restaurant: list[list[int]] = [[] for _ in range(sim_cfg.n_restaurants)]
        diner_request_choice: list[int] = []
        prio_min_req = min(diner_priority) if mechanism == "boomerang" else 0.0
        prio_max_req = max(diner_priority) if mechanism == "boomerang" else 1.0
        for diner_id in range(sim_cfg.n_diners):
            if attacker_share > 0 and diner_id in attacker_ids and period > attack_warmup_periods:
                if rng.random() < 0.75:
                    choice = target_restaurant
                elif rng.random() < 0.40:
                    choice = competitor_restaurant
                else:
                    choice = _sample_restaurant(
                        rng=rng,
                        scores=restaurant_scores,
                        diner_taste=diner_tastes[diner_id],
                        temperature=sim_cfg.choice_temperature,
                        taste_weight=sim_cfg.taste_weight,
                    )
            else:
                if mechanism == "boomerang":
                    prio_norm = (
                        (diner_priority[diner_id] - prio_min_req)
                        / max(prio_max_req - prio_min_req, 1e-6)
                    )
                    adjusted_scores = []
                    for ridx, score in enumerate(restaurant_scores):
                        crowd_ratio = prev_demand[ridx] / max(world.peak_capacity[ridx], 1)
                        crowd_penalty = sim_cfg.boomerang_congestion_penalty * (1.0 - prio_norm) * max(
                            0.0,
                            crowd_ratio - 1.0,
                        )
                        adjusted_scores.append(score - crowd_penalty)
                    choice = _sample_restaurant(
                        rng=rng,
                        scores=adjusted_scores,
                        diner_taste=diner_tastes[diner_id],
                        temperature=sim_cfg.choice_temperature,
                        taste_weight=sim_cfg.taste_weight,
                    )
                else:
                    choice = _sample_restaurant(
                        rng=rng,
                        scores=restaurant_scores,
                        diner_taste=diner_tastes[diner_id],
                        temperature=sim_cfg.choice_temperature,
                        taste_weight=sim_cfg.taste_weight,
                    )
            diner_request_choice.append(choice)
            requests_by_restaurant[choice].append(diner_id)
        prev_demand = [len(reqs) for reqs in requests_by_restaurant]

        allocated_restaurant = [-1 for _ in range(sim_cfg.n_diners)]
        for ridx in range(sim_cfg.n_restaurants):
            requesters = requests_by_restaurant[ridx]
            cap = world.peak_capacity[ridx]
            if len(requesters) <= cap:
                winners = requesters
            else:
                if mechanism == "boomerang":
                    winners = sorted(
                        requesters,
                        key=lambda d: (diner_priority[d], rng.random()),
                        reverse=True,
                    )[:cap]
                else:
                    winners = rng.sample(requesters, k=cap)
            for diner_id in winners:
                allocated_restaurant[diner_id] = ridx

        priority_allocation_gap = 0.0
        if mechanism == "boomerang":
            allocated_priorities = [
                diner_priority[d] for d, r in enumerate(allocated_restaurant) if r >= 0
            ]
            unallocated_priorities = [
                diner_priority[d] for d, r in enumerate(allocated_restaurant) if r < 0
            ]
            if allocated_priorities and unallocated_priorities:
                priority_allocation_gap = (
                    sum(allocated_priorities) / len(allocated_priorities)
                    - sum(unallocated_priorities) / len(unallocated_priorities)
                )

        total_utility = 0.0
        allocated_count = 0
        reviewed_count = 0
        sum_quality = 0.0
        reports_this_period: list[dict[str, Any]] = []
        prio_min = min(diner_priority) if mechanism == "boomerang" else 0.0
        prio_max = max(diner_priority) if mechanism == "boomerang" else 1.0

        for diner_id, ridx in enumerate(allocated_restaurant):
            if ridx < 0:
                continue
            allocated_count += 1
            quality = world.restaurant_quality[ridx]
            sum_quality += quality
            utility = 0.7 * quality + 0.3 * diner_tastes[diner_id][ridx] - scenario_penalty

            signal_prob = _clamp(quality + diner_signal_shift[diner_id], 0.02, 0.98)
            signal = 1 if rng.random() < signal_prob else 0
            review_prob = _clamp(
                sim_cfg.review_prob_base
                - sim_cfg.review_cost
                + 0.20 * abs(signal - quality),
                0.05,
                0.95,
            )
            if mechanism == "boomerang":
                prio_norm = (
                    (diner_priority[diner_id] - prio_min) / max(prio_max - prio_min, 1e-6)
                )
                # Lower-priority diners have more incentive to review and earn future access.
                review_prob = _clamp(
                    review_prob
                    + sim_cfg.boomerang_review_incentive_strength * (1.0 - prio_norm),
                    0.05,
                    0.99,
                )
            submits_review = rng.random() < review_prob
            if submits_review:
                reviewed_count += 1
                utility -= sim_cfg.review_cost
                manipulated = (
                    attacker_share > 0
                    and diner_id in attacker_ids
                    and period > attack_warmup_periods
                )
                if manipulated and ridx == target_restaurant:
                    x_report = 1
                    prediction = 0.95
                elif manipulated and ridx == competitor_restaurant:
                    x_report = 0
                    prediction = 0.05
                else:
                    x_report = int(signal)
                    flip_prob = min(0.30, abs(sim_cfg.prior_misspec_delta) * 0.60)
                    if rng.random() < flip_prob:
                        x_report = 1 - x_report
                    prediction = _clamp(
                        signal_prob
                        + sim_cfg.prior_misspec_delta
                        + rng.gauss(0.0, sim_cfg.prediction_noise_sigma),
                        0.01,
                        0.99,
                    )
                reports_this_period.append(
                    {
                        "diner_id": diner_id,
                        "restaurant_id": ridx,
                        "x": x_report,
                        "y": float(prediction),
                        "period": period,
                    }
                )
            total_utility += utility

        if mechanism != "boomerang":
            for report in reports_this_period:
                ridx = int(report["restaurant_id"])
                x_report = int(report["x"])
                old = restaurant_scores[ridx]
                if mechanism == "baseline_recency":
                    restaurant_scores[ridx] = (
                        (1.0 - sim_cfg.recency_alpha) * old + sim_cfg.recency_alpha * float(x_report)
                    )
                else:
                    count = restaurant_report_count[ridx]
                    restaurant_scores[ridx] = (old * count + float(x_report)) / (count + 1.0)
                restaurant_report_count[ridx] += 1.0

        scored_iscore = [0.0 for _ in range(sim_cfg.n_diners)]
        scored_count = [0 for _ in range(sim_cfg.n_diners)]
        direct_scored_count = [0 for _ in range(sim_cfg.n_diners)]
        fallback_scored_count = [0 for _ in range(sim_cfg.n_diners)]
        current_period_score: dict[int, float] = {}
        fallback_scored = 0
        unresolved_reviews: list[dict[str, Any]] = []
        scored_review_values: list[float] = []
        if mechanism == "boomerang":
            candidate_reviews = pending_reviews + reports_this_period
            by_restaurant: dict[int, list[dict[str, Any]]] = {}
            for review in candidate_reviews:
                ridx = int(review["restaurant_id"])
                by_restaurant.setdefault(ridx, []).append(review)

            unresolved_after_restaurant: list[dict[str, Any]] = []
            for ridx, pool in by_restaurant.items():
                if len(pool) >= 3:
                    for diner_id, score, review_period in _score_review_pool(pool, rng):
                        scored_review_values.append(score)
                        scored_iscore[diner_id] += score
                        scored_count[diner_id] += 1
                        direct_scored_count[diner_id] += 1
                        if review_period == period:
                            current_period_score[diner_id] = score
                else:
                    unresolved_after_restaurant.extend(pool)

            by_bucket: dict[int, list[dict[str, Any]]] = {}
            for review in unresolved_after_restaurant:
                bucket = restaurant_bucket[int(review["restaurant_id"])]
                by_bucket.setdefault(bucket, []).append(review)

            for bucket, pool in by_bucket.items():
                if len(pool) >= 3:
                    scored_reviews = _score_review_pool(pool, rng)
                    fallback_scored += len(scored_reviews)
                    for diner_id, score, review_period in scored_reviews:
                        scored_review_values.append(score)
                        scored_iscore[diner_id] += score
                        scored_count[diner_id] += 1
                        fallback_scored_count[diner_id] += 1
                        if review_period == period:
                            current_period_score[diner_id] = score
                else:
                    unresolved_reviews.extend(pool)

            pending_reviews = unresolved_reviews
            for diner_id in range(sim_cfg.n_diners):
                neutralized_signal = 0.0
                if scored_count[diner_id] > 0:
                    neutralized_signal = (
                        scored_iscore[diner_id] / scored_count[diner_id]
                    ) - 1.0
                diner_priority[diner_id] = update_priority(
                    prev_priority=diner_priority[diner_id],
                    gamma=sim_cfg.gamma,
                    scored_signal=neutralized_signal,
                )
                if scored_count[diner_id] > 0:
                    direct_share = direct_scored_count[diner_id] / scored_count[diner_id]
                    fallback_share = fallback_scored_count[diner_id] / scored_count[diner_id]
                    evidence_quality = direct_share + 0.6 * fallback_share
                    diner_confidence[diner_id] = _clamp(
                        sim_cfg.boomerang_confidence_decay * diner_confidence[diner_id]
                        + sim_cfg.boomerang_confidence_step * evidence_quality,
                        0.4,
                        1.2,
                    )
                    diner_trust[diner_id] = _clamp(
                        sim_cfg.boomerang_trust_decay * diner_trust[diner_id]
                        + sim_cfg.boomerang_trust_step * neutralized_signal * diner_confidence[diner_id],
                        0.5,
                        1.8,
                    )
                else:
                    diner_confidence[diner_id] = _clamp(
                        sim_cfg.boomerang_confidence_decay * diner_confidence[diner_id],
                        0.4,
                        1.2,
                    )
                    diner_trust[diner_id] = _clamp(
                        sim_cfg.boomerang_trust_decay * diner_trust[diner_id],
                        0.5,
                        1.8,
                    )
            # Iscore-weighted review influence: higher-fidelity reports move rankings more.
            for report in reports_this_period:
                ridx = int(report["restaurant_id"])
                x_report = float(report["x"])
                diner_id = int(report["diner_id"])
                score = current_period_score.get(diner_id, 1.0)
                review_weight = 1.0 + sim_cfg.boomerang_score_weight_scale * _clamp(
                    score - 1.0,
                    0.0,
                    1.0,
                )
                old = restaurant_scores[ridx]
                count = restaurant_report_count[ridx]
                restaurant_scores[ridx] = (
                    (old * count + review_weight * x_report) / (count + review_weight)
                )
                restaurant_report_count[ridx] = count + review_weight
        max_iscore = max(scored_review_values) if scored_review_values else 0.0
        min_iscore = min(scored_review_values) if scored_review_values else 0.0

        mean_utility = total_utility / sim_cfg.n_diners if sim_cfg.n_diners else 0.0
        participation_rate = reviewed_count / sim_cfg.n_diners if sim_cfg.n_diners else 0.0
        allocation_quality = sum_quality / allocated_count if allocated_count else 0.0
        fallback_rate = (
            fallback_scored / reviewed_count if reviewed_count > 0 else 0.0
        )
        pending_queue_size = len(pending_reviews) if mechanism == "boomerang" else 0
        mean_priority = (
            sum(diner_priority) / len(diner_priority) if mechanism == "boomerang" else 0.0
        )
        mean_trust = (
            sum(diner_trust) / len(diner_trust) if mechanism == "boomerang" else 0.0
        )
        mean_confidence = (
            sum(diner_confidence) / len(diner_confidence) if mechanism == "boomerang" else 0.0
        )
        ranked_restaurants = sorted(
            range(sim_cfg.n_restaurants),
            key=lambda r: restaurant_scores[r],
            reverse=True,
        )
        target_rank = ranked_restaurants.index(target_restaurant) + 1
        period_rows.append(
            {
                "mechanism": mechanism,
                "scenario": scenario,
                "seed": seed,
                "period": period,
                "mean_utility": round(mean_utility, 6),
                "participation_rate": round(participation_rate, 6),
                "allocation_quality": round(allocation_quality, 6),
                "fallback_rate": round(fallback_rate, 6),
                "allocated_fraction": round(allocated_count / sim_cfg.n_diners, 6),
                "review_count": reviewed_count,
                "pending_queue_size": pending_queue_size,
                "mean_priority": round(mean_priority, 6),
                "max_iscore": round(max_iscore, 6),
                "min_iscore": round(min_iscore, 6),
                "priority_allocation_gap": round(priority_allocation_gap, 6),
                "attacker_share": round(attacker_share, 4),
                "target_restaurant": target_restaurant,
                "target_rank": target_rank,
                "mean_trust": round(mean_trust, 6),
                "mean_confidence": round(mean_confidence, 6),
            }
        )
    return period_rows

