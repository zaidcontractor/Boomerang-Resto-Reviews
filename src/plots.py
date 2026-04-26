from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

MECH_COLORS = {
    "baseline_mean": "#1f77b4",
    "baseline_recency": "#ff7f0e",
    "boomerang": "#2ca02c",
}
DIAG_COLORS = {
    "fallback_rate": "#d62728",
    "pending_queue_size": "#9467bd",
    "mean_priority": "#17becf",
}


def _read_csv_rows(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as fp:
        reader = csv.DictReader(fp)
        return list(reader)


def _build_welfare_timeseries(raw_files: list[Path]) -> dict[str, dict[str, list[float]]]:
    grouped: dict[str, dict[str, dict[int, list[float]]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(list))
    )
    for raw_file in raw_files:
        for row in _read_csv_rows(raw_file):
            scenario = str(row["scenario"])
            mechanism = str(row["mechanism"])
            period = int(row["period"])
            grouped[scenario][mechanism][period].append(float(row["mean_utility"]))

    out: dict[str, dict[str, list[float]]] = defaultdict(dict)
    for scenario, by_mech in grouped.items():
        for mechanism, by_period in by_mech.items():
            series = []
            for period in sorted(by_period.keys()):
                vals = by_period[period]
                series.append(sum(vals) / len(vals))
            out[scenario][mechanism] = series
    return out


def _plot_welfare_vs_time(timeseries: dict[str, dict[str, list[float]]], figure_dir: Path) -> list[str]:
    outputs: list[str] = []
    for scenario, mechanism_map in timeseries.items():
        fig, ax = plt.subplots(figsize=(9, 5))
        for mechanism, series in sorted(mechanism_map.items()):
            xs = list(range(1, len(series) + 1))
            ax.plot(
                xs,
                series,
                label=mechanism,
                linewidth=2.2,
                color=MECH_COLORS.get(mechanism, "#444444"),
            )
        ax.set_title(f"Welfare vs Time ({scenario})")
        ax.set_xlabel("Period (t)")
        ax.set_ylabel("Mean utility (utility units / diner-period)")
        ax.grid(alpha=0.3)
        ax.legend()
        out_path = figure_dir / f"welfare_vs_time__{scenario}.png"
        fig.tight_layout()
        fig.savefig(out_path, dpi=140)
        plt.close(fig)
        outputs.append(str(out_path))
    return outputs


def _plot_summary_bars(summary_files: list[Path], figure_dir: Path) -> list[str]:
    per_scenario: dict[str, list[dict]] = defaultdict(list)
    for summary_file in summary_files:
        rows = _read_csv_rows(summary_file)
        if rows:
            per_scenario[str(rows[0]["scenario"])].append(rows[0])

    outputs: list[str] = []
    for scenario, rows in per_scenario.items():
        rows = sorted(rows, key=lambda r: str(r["mechanism"]))
        mechanisms = [str(r["mechanism"]) for r in rows]
        metric_specs = [
            ("mean_utility", "Mean Utility by Mechanism", "Mean utility (utility units / diner-period)"),
            ("participation_rate", "Participation by Mechanism", "Participation rate (reviews / diner-period, proportion)"),
            ("allocation_quality", "Allocation Quality by Mechanism", "Allocation quality (latent quality score, 0-1)"),
            ("allocated_fraction", "Allocation Coverage by Mechanism", "Allocated fraction (allocated diners / total diners)"),
        ]
        for metric, title, y_label in metric_specs:
            values = [float(r[metric]) for r in rows]
            colors = [MECH_COLORS.get(m, "#444444") for m in mechanisms]
            fig, ax = plt.subplots(figsize=(8, 4.8))
            ax.bar(mechanisms, values, color=colors)
            ax.set_title(f"{title} ({scenario})")
            ax.set_xlabel("Mechanism")
            ax.set_ylabel(y_label)
            ax.tick_params(axis="x", rotation=20)
            ax.grid(axis="y", alpha=0.25)
            out_path = figure_dir / f"{metric}__{scenario}.png"
            fig.tight_layout()
            fig.savefig(out_path, dpi=150)
            plt.close(fig)
            outputs.append(str(out_path))
    return outputs


def _plot_boomerang_diagnostics(raw_files: list[Path], figure_dir: Path) -> list[str]:
    rows = []
    for raw_file in raw_files:
        for row in _read_csv_rows(raw_file):
            if str(row["mechanism"]) == "boomerang":
                rows.append(row)
    if not rows:
        return []

    by_scenario: dict[str, dict[int, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        scenario = str(row["scenario"])
        period = int(row["period"])
        by_scenario[scenario][period].append(row)

    outputs: list[str] = []
    for scenario, period_map in by_scenario.items():
        periods = sorted(period_map.keys())
        fallback_series = []
        pending_series = []
        priority_series = []
        for period in periods:
            batch = period_map[period]
            fallback_series.append(
                sum(float(r["fallback_rate"]) for r in batch) / len(batch)
            )
            pending_series.append(
                sum(float(r["pending_queue_size"]) for r in batch) / len(batch)
            )
            priority_series.append(
                sum(float(r["mean_priority"]) for r in batch) / len(batch)
            )
        diag_specs = [
            (
                "fallback_rate",
                fallback_series,
                "Fallback scoring rate over time",
                "Fallback rate (fallback-scored reviews / submitted reviews)",
            ),
            (
                "pending_queue_size",
                pending_series,
                "Deferred review queue over time",
                "Pending queue size (reviews)",
            ),
            (
                "mean_priority",
                priority_series,
                "Mean boomerang priority over time",
                "Mean priority (priority points)",
            ),
        ]
        for metric_name, series, title, y_label in diag_specs:
            fig, ax = plt.subplots(figsize=(8.6, 4.8))
            ax.plot(
                periods,
                series,
                color=DIAG_COLORS.get(metric_name, "#444444"),
                linewidth=2.2,
            )
            ax.set_title(f"{title} ({scenario})")
            ax.set_xlabel("Period (t)")
            ax.set_ylabel(y_label)
            ax.grid(alpha=0.3)
            out_path = figure_dir / f"boomerang_{metric_name}__{scenario}.png"
            fig.tight_layout()
            fig.savefig(out_path, dpi=150)
            plt.close(fig)
            outputs.append(str(out_path))
    return outputs


def _plot_attack_robustness(summary_files: list[Path], figure_dir: Path) -> list[str]:
    scenario_rows: dict[str, list[dict]] = defaultdict(list)
    for summary_file in summary_files:
        rows = _read_csv_rows(summary_file)
        if rows:
            scenario_rows[str(rows[0]["scenario"])].append(rows[0])

    clean_by_mech: dict[str, dict] = {}
    attack_rows: list[dict] = []
    for scenario, rows in scenario_rows.items():
        for row in rows:
            mechanism = str(row["mechanism"])
            if scenario == "clean":
                clean_by_mech[mechanism] = row
            elif scenario.startswith("attacks_share_"):
                attack_rows.append(row)
    if not attack_rows:
        return []

    by_mech: dict[str, list[dict]] = defaultdict(list)
    for row in attack_rows:
        by_mech[str(row["mechanism"])].append(row)

    welfare_plot_data: dict[str, tuple[list[float], list[float]]] = {}
    rank_plot_data: dict[str, tuple[list[float], list[float]]] = {}
    for mechanism, rows in by_mech.items():
        rows_sorted = sorted(rows, key=lambda r: float(r["attacker_share"]))
        shares = [100.0 * float(r["attacker_share"]) for r in rows_sorted]
        clean_row = clean_by_mech.get(mechanism)
        clean_welfare = float(clean_row["mean_utility"]) if clean_row else 1.0
        clean_rank = float(clean_row["target_rank"]) if clean_row else None

        welfare_drop = []
        rank_shift = []
        for row in rows_sorted:
            attacked_welfare = float(row["mean_utility"])
            drop_pct = 100.0 * (clean_welfare - attacked_welfare) / max(abs(clean_welfare), 1e-6)
            welfare_drop.append(drop_pct)
            attacked_rank = float(row["target_rank"])
            if clean_rank is None:
                rank_shift.append(0.0)
            else:
                rank_shift.append(clean_rank - attacked_rank)
        welfare_plot_data[mechanism] = (shares, welfare_drop)
        rank_plot_data[mechanism] = (shares, rank_shift)

    outputs: list[str] = []
    fig, ax = plt.subplots(figsize=(9, 5))
    for mechanism, (xvals, yvals) in sorted(welfare_plot_data.items()):
        ax.plot(
            xvals,
            yvals,
            marker="o",
            linewidth=2.2,
            color=MECH_COLORS.get(mechanism, "#444444"),
            label=mechanism,
        )
    ax.set_title("Welfare degradation under attack")
    ax.set_xlabel("Attacker share (%)")
    ax.set_ylabel("Welfare degradation (%) vs clean")
    ax.grid(alpha=0.3)
    ax.legend()
    out_path = figure_dir / "welfare_degradation_vs_attacker_share.png"
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    outputs.append(str(out_path))

    fig, ax = plt.subplots(figsize=(9, 5))
    for mechanism, (xvals, yvals) in sorted(rank_plot_data.items()):
        ax.plot(
            xvals,
            yvals,
            marker="o",
            linewidth=2.2,
            color=MECH_COLORS.get(mechanism, "#444444"),
            label=mechanism,
        )
    ax.axhline(0.0, color="#444444", linestyle="--", linewidth=1.2)
    ax.set_title("Target-rank shift under attack")
    ax.set_xlabel("Attacker share (%)")
    ax.set_ylabel("Target rank shift (rank positions; positive = promoted)")
    ax.grid(alpha=0.3)
    ax.legend()
    out_path = figure_dir / "target_rank_shift_vs_attacker_share.png"
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    outputs.append(str(out_path))
    return outputs


def _plot_stage4_sensitivity(summary_files: list[Path], figure_dir: Path) -> list[str]:
    rows = []
    for summary_file in summary_files:
        file_rows = _read_csv_rows(summary_file)
        if file_rows and str(file_rows[0]["scenario"]).startswith("stage4_"):
            rows.append(file_rows[0])
    if not rows:
        return []

    by_scenario_mech: dict[tuple[str, str], dict] = {
        (str(r["scenario"]), str(r["mechanism"])): r for r in rows
    }

    outputs: list[str] = []

    # Participation vs review cost
    cost_scenarios = sorted(
        {str(r["scenario"]) for r in rows if str(r["scenario"]).startswith("stage4_cost_")}
    )
    if cost_scenarios:
        fig, ax = plt.subplots(figsize=(8.8, 5.0))
        for mech in ["baseline_mean", "boomerang"]:
            xs = []
            ys = []
            for sc in cost_scenarios:
                row = by_scenario_mech.get((sc, mech))
                if row:
                    xs.append(float(sc.split("_")[-1]) / 100.0)
                    ys.append(float(row["participation_rate"]))
            if xs:
                ax.plot(
                    xs,
                    ys,
                    marker="o",
                    linewidth=2.2,
                    label=mech,
                    color=MECH_COLORS.get(mech, "#444444"),
                )
        ax.set_title("Participation vs Review Cost (Stage 4)")
        ax.set_xlabel("Review effort cost (cost units)")
        ax.set_ylabel("Participation rate (reviews / diner-period, proportion)")
        ax.grid(alpha=0.3)
        ax.legend()
        out_path = figure_dir / "stage4_participation_vs_review_cost.png"
        fig.tight_layout()
        fig.savefig(out_path, dpi=150)
        plt.close(fig)
        outputs.append(str(out_path))

    # Delta CI lines by sweep
    ci_path = figure_dir.parent / "summary" / "stage4_delta_ci.csv"
    if ci_path.exists():
        ci_rows = _read_csv_rows(ci_path)
        for sweep in ["prior_misspec", "prediction_noise", "sparsity_restaurants"]:
            sweep_rows = [r for r in ci_rows if str(r["sweep"]) == sweep]
            if not sweep_rows:
                continue
            sweep_rows.sort(key=lambda r: float(r["sweep_value"]))
            xs = [float(r["sweep_value"]) for r in sweep_rows]
            ys = [float(r["mean_delta_boomerang_minus_baseline"]) for r in sweep_rows]
            lows = [float(r["ci95_low"]) for r in sweep_rows]
            highs = [float(r["ci95_high"]) for r in sweep_rows]

            fig, ax = plt.subplots(figsize=(8.8, 5.0))
            ax.plot(xs, ys, color=MECH_COLORS["boomerang"], marker="o", linewidth=2.2)
            ax.fill_between(xs, lows, highs, color=MECH_COLORS["boomerang"], alpha=0.20)
            ax.axhline(0.0, color="#444444", linestyle="--", linewidth=1.2)
            if sweep == "prior_misspec":
                ax.set_xlabel("Prior misspecification delta (probability points)")
                title = "Welfare delta vs prior misspecification"
            elif sweep == "prediction_noise":
                ax.set_xlabel("Prediction noise sigma (probability points)")
                title = "Welfare delta vs cognitive prediction noise"
            else:
                ax.set_xlabel("Restaurant count (restaurants)")
                title = "Welfare delta vs sparsity level"
            ax.set_title(f"{title} (Stage 4)")
            ax.set_ylabel("Boomerang - baseline mean utility (utility units / diner-period)")
            ax.grid(alpha=0.3)
            out_path = figure_dir / f"stage4_delta_vs_{sweep}.png"
            fig.tight_layout()
            fig.savefig(out_path, dpi=150)
            plt.close(fig)
            outputs.append(str(out_path))

    # Heatmap: prior misspec x cognitive noise -> mean welfare delta
    if ci_path.exists():
        paired_path = figure_dir.parent / "summary" / "stage4_paired_deltas.csv"
        if paired_path.exists():
            paired_rows = _read_csv_rows(paired_path)
            prior_vals = [0.00, 0.05, 0.10, 0.20]
            noise_vals = [0.03, 0.07, 0.14]
            matrix = np.zeros((len(noise_vals), len(prior_vals)))
            matrix[:] = np.nan
            for i, noise in enumerate(noise_vals):
                for j, prior in enumerate(prior_vals):
                    prior_scenario = f"stage4_prior_{int(round(prior * 100)):02d}"
                    noise_scenario = f"stage4_noise_{int(round(noise * 100)):02d}"
                    prior_deltas = [
                        float(r["delta_boomerang_minus_baseline"])
                        for r in paired_rows
                        if str(r["scenario"]) == prior_scenario
                    ]
                    noise_deltas = [
                        float(r["delta_boomerang_minus_baseline"])
                        for r in paired_rows
                        if str(r["scenario"]) == noise_scenario
                    ]
                    if prior_deltas and noise_deltas:
                        matrix[i, j] = 0.5 * (mean(prior_deltas) + mean(noise_deltas))

            fig, ax = plt.subplots(figsize=(8.6, 5.4))
            im = ax.imshow(matrix, cmap="coolwarm", aspect="auto")
            ax.set_xticks(range(len(prior_vals)))
            ax.set_xticklabels([f"{p:.2f}" for p in prior_vals])
            ax.set_yticks(range(len(noise_vals)))
            ax.set_yticklabels([f"{n:.2f}" for n in noise_vals])
            ax.set_xlabel("Prior misspecification delta (probability points)")
            ax.set_ylabel("Prediction noise sigma (probability points)")
            ax.set_title("Stage 4 sensitivity heatmap: welfare delta")
            cbar = fig.colorbar(im, ax=ax)
            cbar.set_label("Boomerang - baseline mean utility (utility units / diner-period)")
            out_path = figure_dir / "stage4_heatmap_prior_x_noise_welfare_delta.png"
            fig.tight_layout()
            fig.savefig(out_path, dpi=150)
            plt.close(fig)
            outputs.append(str(out_path))

    return outputs


def plot_only_mode(*, results_dir: Path) -> list[str]:
    raw_dir = results_dir / "raw"
    summary_dir = results_dir / "summary"
    figure_dir = results_dir / "figures"
    figure_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)
    summary_dir.mkdir(parents=True, exist_ok=True)

    summary_files = sorted(summary_dir.glob("*__summary.csv"))
    raw_files = sorted(raw_dir.glob("*__raw.csv"))
    if not summary_files or not raw_files:
        return []

    artifacts: list[str] = []
    timeseries = _build_welfare_timeseries(raw_files)
    artifacts.extend(_plot_welfare_vs_time(timeseries, figure_dir))
    artifacts.extend(_plot_summary_bars(summary_files, figure_dir))
    artifacts.extend(_plot_boomerang_diagnostics(raw_files, figure_dir))
    artifacts.extend(_plot_attack_robustness(summary_files, figure_dir))
    artifacts.extend(_plot_stage4_sensitivity(summary_files, figure_dir))
    return artifacts

