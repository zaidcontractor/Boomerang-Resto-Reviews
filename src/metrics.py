from __future__ import annotations

from statistics import mean


def summarize_records(records: list[dict]) -> dict[str, float]:
    if not records:
        return {
            "n_records": 0.0,
            "mean_utility": 0.0,
            "participation_rate": 0.0,
            "allocation_quality": 0.0,
            "fallback_rate": 0.0,
            "allocated_fraction": 0.0,
            "review_count": 0.0,
            "pending_queue_size": 0.0,
            "mean_priority": 0.0,
            "max_iscore": 0.0,
            "min_iscore": 0.0,
            "priority_allocation_gap": 0.0,
            "attacker_share": 0.0,
            "target_rank": 0.0,
            "mean_trust": 0.0,
            "mean_confidence": 0.0,
        }
    return {
        "n_records": float(len(records)),
        "mean_utility": mean(float(r["mean_utility"]) for r in records),
        "participation_rate": mean(float(r["participation_rate"]) for r in records),
        "allocation_quality": mean(float(r["allocation_quality"]) for r in records),
        "fallback_rate": mean(float(r["fallback_rate"]) for r in records),
        "allocated_fraction": mean(float(r["allocated_fraction"]) for r in records),
        "review_count": mean(float(r["review_count"]) for r in records),
        "pending_queue_size": mean(float(r["pending_queue_size"]) for r in records),
        "mean_priority": mean(float(r["mean_priority"]) for r in records),
        "max_iscore": mean(float(r["max_iscore"]) for r in records),
        "min_iscore": mean(float(r["min_iscore"]) for r in records),
        "priority_allocation_gap": mean(float(r["priority_allocation_gap"]) for r in records),
        "attacker_share": mean(float(r["attacker_share"]) for r in records),
        "target_rank": mean(float(r["target_rank"]) for r in records),
        "mean_trust": mean(float(r["mean_trust"]) for r in records),
        "mean_confidence": mean(float(r["mean_confidence"]) for r in records),
    }

