from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from src.config import SimulationConfig, config_hash, default_seed_list
from src.attacks import parse_attack_shares
from src.experiments import (
    deterministic_replay_check,
    run_experiment,
    write_manifest,
    write_raw_and_summary,
)
from src.plots import plot_only_mode
from src.stage4 import run_stage4_sweeps


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Boomerang simulation runner")
    parser.add_argument(
        "--mechanism",
        choices=["baseline_mean", "baseline_recency", "boomerang"],
        default="baseline_mean",
        help="Mechanism to run for non --all execution",
    )
    parser.add_argument(
        "--scenario",
        default="clean",
        help="Scenario name (e.g., clean, attacks, misspecified_prior)",
    )
    parser.add_argument(
        "--seeds",
        type=int,
        default=20,
        help="Number of seeds for the experiment",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Run all mechanisms for the selected scenario",
    )
    parser.add_argument(
        "--plot-only",
        action="store_true",
        help="Rebuild figures from summary files only",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run deterministic replay check only",
    )
    parser.add_argument(
        "--attack-shares",
        default="0.00,0.05,0.10,0.20",
        help="Comma-separated attacker shares for attack sweeps",
    )
    parser.add_argument(
        "--stage4",
        action="store_true",
        help="Run Stage-4 sensitivity sweeps (prior, noise, cost, sparsity)",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parent
    results_dir = project_root / "results"
    sim_cfg = SimulationConfig()

    if args.plot_only:
        generated = plot_only_mode(results_dir=results_dir)
        print(json.dumps({"mode": "plot_only", "artifacts": generated}, indent=2))
        return

    if args.dry_run:
        replay_ok = deterministic_replay_check(
            mechanism="baseline_mean",
            scenario="clean",
            seed=7,
            sim_cfg=sim_cfg,
            attacker_share=0.0,
        )
        status = {"mode": "dry_run", "deterministic_replay_ok": replay_ok}
        print(json.dumps(status, indent=2))
        if not replay_ok:
            raise SystemExit(1)
        return

    if args.stage4:
        seeds = default_seed_list(args.seeds)
        stage4_output = run_stage4_sweeps(
            results_dir=results_dir,
            base_cfg=sim_cfg,
            seeds=seeds,
        )
        print(json.dumps({"mode": "stage4", **stage4_output}, indent=2))
        return

    mechanisms = (
        ["baseline_mean", "baseline_recency", "boomerang"]
        if args.all
        else [args.mechanism]
    )
    seeds = default_seed_list(args.seeds)

    all_records = []
    all_summaries = []
    scenarios_to_run: list[tuple[str, float]] = []
    if args.scenario == "attacks":
        shares = parse_attack_shares(args.attack_shares)
        for share in shares:
            scenario_label = f"attacks_share_{int(round(share * 100)):02d}"
            scenarios_to_run.append((scenario_label, share))
    else:
        scenarios_to_run.append((args.scenario, 0.0))

    for scenario_label, attacker_share in scenarios_to_run:
        for mechanism in mechanisms:
            records = run_experiment(
                mechanism=mechanism,
                scenario=scenario_label,
                seeds=seeds,
                sim_cfg=sim_cfg,
                attacker_share=attacker_share,
            )
            raw_path, summary_path, summary_rows = write_raw_and_summary(
                records=records,
                mechanism=mechanism,
                scenario=scenario_label,
                results_dir=results_dir,
            )
            all_records.append(str(raw_path))
            all_summaries.append(str(summary_path))
            print(
                json.dumps(
                    {
                        "mechanism": mechanism,
                        "scenario": scenario_label,
                        "attacker_share": attacker_share,
                        "records": len(records),
                        "raw_file": str(raw_path),
                        "summary_file": str(summary_path),
                        "summary_rows": len(summary_rows),
                    },
                    indent=2,
                )
            )

    write_manifest(
        manifest_path=results_dir / "manifest.json",
        payload={
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "scenario": args.scenario,
            "mechanisms": mechanisms,
            "seed_count": len(seeds),
            "seed_list": seeds,
            "attack_shares_arg": args.attack_shares,
            "config_hash": config_hash(sim_cfg),
            "raw_files": all_records,
            "summary_files": all_summaries,
        },
    )


if __name__ == "__main__":
    main()

