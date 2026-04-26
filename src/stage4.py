from __future__ import annotations

import csv
from dataclasses import replace
from pathlib import Path
from random import Random
from statistics import mean

from src.config import SimulationConfig
from src.experiments import run_experiment, write_raw_and_summary


def _bootstrap_ci(values: list[float], n_boot: int = 1500, alpha: float = 0.05) -> tuple[float, float]:
    if not values:
        return (0.0, 0.0)
    rng = Random(20260424)
    samples = []
    n = len(values)
    for _ in range(n_boot):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        samples.append(mean(sample))
    samples.sort()
    low_idx = int((alpha / 2) * (n_boot - 1))
    high_idx = int((1 - alpha / 2) * (n_boot - 1))
    return samples[low_idx], samples[high_idx]


def _mean_utility_by_seed(records: list[dict]) -> dict[int, float]:
    by_seed: dict[int, list[float]] = {}
    for row in records:
        seed = int(row["seed"])
        by_seed.setdefault(seed, []).append(float(row["mean_utility"]))
    return {seed: mean(vals) for seed, vals in by_seed.items()}


def run_stage4_sweeps(*, results_dir: Path, base_cfg: SimulationConfig, seeds: list[int]) -> dict:
    mechanisms = ["baseline_mean", "boomerang"]
    scenario_runs: list[tuple[str, SimulationConfig, str, float]] = []

    # Prior misspecification sweep
    for delta in [0.00, 0.05, 0.10, 0.20]:
        scenario_runs.append(
            (
                f"stage4_prior_{int(round(delta * 100)):02d}",
                replace(base_cfg, prior_misspec_delta=delta),
                "prior_misspec",
                delta,
            )
        )

    # Cognitive noise sweep
    for sigma in [0.03, 0.07, 0.14]:
        scenario_runs.append(
            (
                f"stage4_noise_{int(round(sigma * 100)):02d}",
                replace(base_cfg, prediction_noise_sigma=sigma),
                "prediction_noise",
                sigma,
            )
        )

    # Review cost sweep
    for cost in [0.00, 0.03, 0.06, 0.10]:
        scenario_runs.append(
            (
                f"stage4_cost_{int(round(cost * 100)):02d}",
                replace(base_cfg, review_cost=cost),
                "review_cost",
                cost,
            )
        )

    # Sparse cohort sweep via more restaurants (same diners)
    for n_restaurants in [80, 120, 160]:
        scenario_runs.append(
            (
                f"stage4_sparsity_r{n_restaurants}",
                replace(base_cfg, n_restaurants=n_restaurants),
                "sparsity_restaurants",
                float(n_restaurants),
            )
        )

    paired_delta_rows: list[dict] = []
    ci_rows: list[dict] = []
    run_manifest_rows: list[dict] = []

    for scenario_name, cfg, sweep_name, sweep_value in scenario_runs:
        per_mech_records: dict[str, list[dict]] = {}
        for mechanism in mechanisms:
            records = run_experiment(
                mechanism=mechanism,
                scenario=scenario_name,
                seeds=seeds,
                sim_cfg=cfg,
                attacker_share=0.0,
            )
            raw_path, summary_path, _ = write_raw_and_summary(
                records=records,
                mechanism=mechanism,
                scenario=scenario_name,
                results_dir=results_dir,
            )
            run_manifest_rows.append(
                {
                    "scenario": scenario_name,
                    "sweep": sweep_name,
                    "sweep_value": sweep_value,
                    "mechanism": mechanism,
                    "raw_file": str(raw_path),
                    "summary_file": str(summary_path),
                }
            )
            per_mech_records[mechanism] = records

        baseline_by_seed = _mean_utility_by_seed(per_mech_records["baseline_mean"])
        boomerang_by_seed = _mean_utility_by_seed(per_mech_records["boomerang"])
        deltas = []
        for seed in seeds:
            b = baseline_by_seed[int(seed)]
            bo = boomerang_by_seed[int(seed)]
            delta = bo - b
            deltas.append(delta)
            paired_delta_rows.append(
                {
                    "scenario": scenario_name,
                    "sweep": sweep_name,
                    "sweep_value": sweep_value,
                    "seed": int(seed),
                    "baseline_mean_utility": round(b, 6),
                    "boomerang_utility": round(bo, 6),
                    "delta_boomerang_minus_baseline": round(delta, 6),
                }
            )

        ci_low, ci_high = _bootstrap_ci(deltas)
        ci_rows.append(
            {
                "scenario": scenario_name,
                "sweep": sweep_name,
                "sweep_value": sweep_value,
                "mean_delta_boomerang_minus_baseline": round(mean(deltas), 6),
                "ci95_low": round(ci_low, 6),
                "ci95_high": round(ci_high, 6),
                "seed_count": len(seeds),
            }
        )

    summary_dir = results_dir / "summary"
    summary_dir.mkdir(parents=True, exist_ok=True)

    paired_path = summary_dir / "stage4_paired_deltas.csv"
    with paired_path.open("w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(paired_delta_rows[0].keys()))
        writer.writeheader()
        for row in paired_delta_rows:
            writer.writerow(row)

    ci_path = summary_dir / "stage4_delta_ci.csv"
    with ci_path.open("w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(ci_rows[0].keys()))
        writer.writeheader()
        for row in ci_rows:
            writer.writerow(row)

    manifest_path = summary_dir / "stage4_run_manifest.csv"
    with manifest_path.open("w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(run_manifest_rows[0].keys()))
        writer.writeheader()
        for row in run_manifest_rows:
            writer.writerow(row)

    return {
        "paired_deltas_file": str(paired_path),
        "delta_ci_file": str(ci_path),
        "stage4_manifest_file": str(manifest_path),
        "scenario_count": len(scenario_runs),
    }

