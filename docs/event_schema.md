# Event Schema (Stage 0)

This document defines the output schema for raw and summary result files.

## Raw Events (`results/raw/*__raw.csv`)

Each row corresponds to one period-level record for a given mechanism, scenario, and seed.

Required columns:

- `mechanism` (string): mechanism identifier.
- `scenario` (string): scenario identifier.
- `seed` (int): simulation random seed.
- `period` (int): period index (1-based).
- `mean_utility` (float): period-average utility across diners.
- `participation_rate` (float): period review submissions divided by diner count.
- `allocation_quality` (float): mean latent quality of allocated visits in period.
- `fallback_rate` (float): sparse-cohort fallback rate (placeholder for baselines).
- `allocated_fraction` (float): fraction of diners allocated to a reservation in period.
- `review_count` (int): number of submitted reviews in the period.
- `pending_queue_size` (int): number of deferred unscored reviews after period scoring.
- `mean_priority` (float): mean diner priority after period update (proposal mechanism; baseline rows use `0.0`).
- `max_iscore` (float): max scored iscore assigned in the period (proposal mechanism; baseline rows use `0.0`).
- `min_iscore` (float): min scored iscore assigned in the period (proposal mechanism; baseline rows use `0.0`).
- `priority_allocation_gap` (float): mean pre-allocation priority of allocated diners minus unallocated diners.
- `attacker_share` (float): fraction of attackers in diner population for this run.
- `target_restaurant` (int): attacked target restaurant id used for rank-shift tracking.
- `target_rank` (int): rank position of target restaurant by current mechanism score (1 is best).
- `mean_trust` (float): mean boomerang reviewer-trust state after period update (baseline rows use `0.0`).
- `mean_confidence` (float): mean boomerang score-confidence state after period update (baseline rows use `0.0`).

## Summary Events (`results/summary/*__summary.csv`)

Each row aggregates one mechanism-scenario experiment across all seeds and periods.

Required columns:

- `mechanism` (string)
- `scenario` (string)
- `n_records` (float): number of seed runs included.
- `mean_utility` (float): average over all period rows.
- `participation_rate` (float): average over all period rows.
- `allocation_quality` (float): average over all period rows.
- `fallback_rate` (float): average over all period rows.
- `allocated_fraction` (float): average over all period rows.
- `review_count` (float): average reviews per period.
- `pending_queue_size` (float): average deferred queue size over periods.
- `mean_priority` (float): average mean-priority level over periods.
- `max_iscore` (float): average period-level max iscore.
- `min_iscore` (float): average period-level min iscore.
- `priority_allocation_gap` (float): average allocation priority gap over periods.
- `attacker_share` (float): scenario attacker fraction.
- `target_rank` (float): average target restaurant rank over periods.
- `mean_trust` (float): average boomerang trust-state level over periods.
- `mean_confidence` (float): average boomerang confidence-state level over periods.

## Manifest (`results/manifest.json`)

Metadata captured after each non-dry run:

- created timestamp (`created_at_utc`)
- scenario
- mechanism list
- seed count and seed list
- config hash
- raw and summary artifact paths

