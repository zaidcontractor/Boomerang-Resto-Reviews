from __future__ import annotations

import csv
import json
from pathlib import Path

from src.config import SimulationConfig
from src.metrics import summarize_records
from src.simulate import run_single_simulation


def run_experiment(
    *,
    mechanism: str,
    scenario: str,
    seeds: list[int],
    sim_cfg: SimulationConfig,
    attacker_share: float = 0.0,
) -> list[dict]:
    all_rows: list[dict] = []
    for seed in seeds:
        rows = run_single_simulation(
            mechanism=mechanism,
            scenario=scenario,
            seed=seed,
            sim_cfg=sim_cfg,
            attacker_share=attacker_share,
        )
        all_rows.extend(rows)
    return all_rows


def write_raw_and_summary(
    *,
    records: list[dict],
    mechanism: str,
    scenario: str,
    results_dir: Path,
) -> tuple[Path, Path, list[dict]]:
    raw_dir = results_dir / "raw"
    summary_dir = results_dir / "summary"
    raw_dir.mkdir(parents=True, exist_ok=True)
    summary_dir.mkdir(parents=True, exist_ok=True)

    raw_path = raw_dir / f"{scenario}__{mechanism}__raw.csv"
    summary_path = summary_dir / f"{scenario}__{mechanism}__summary.csv"

    fieldnames = list(records[0].keys()) if records else ["mechanism", "scenario", "seed"]
    with raw_path.open("w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(fp, fieldnames=fieldnames)
        writer.writeheader()
        for row in records:
            writer.writerow(row)

    summary = summarize_records(records)
    summary_row = {
        "mechanism": mechanism,
        "scenario": scenario,
        **{k: round(v, 6) for k, v in summary.items()},
    }
    with summary_path.open("w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(summary_row.keys()))
        writer.writeheader()
        writer.writerow(summary_row)

    return raw_path, summary_path, [summary_row]


def deterministic_replay_check(
    *,
    mechanism: str,
    scenario: str,
    seed: int,
    sim_cfg: SimulationConfig,
    attacker_share: float = 0.0,
) -> bool:
    run_a = run_single_simulation(
        mechanism=mechanism,
        scenario=scenario,
        seed=seed,
        sim_cfg=sim_cfg,
        attacker_share=attacker_share,
    )
    run_b = run_single_simulation(
        mechanism=mechanism,
        scenario=scenario,
        seed=seed,
        sim_cfg=sim_cfg,
        attacker_share=attacker_share,
    )
    return run_a == run_b


def write_manifest(*, manifest_path: Path, payload: dict) -> None:
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with manifest_path.open("w", encoding="utf-8") as fp:
        json.dump(payload, fp, indent=2, sort_keys=True)

