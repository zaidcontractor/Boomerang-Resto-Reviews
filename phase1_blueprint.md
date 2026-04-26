# Phase 1 Blueprint: Synthetic Boomerang Restaurant Review Simulation

## Goal
Build a local, terminal-first simulation that compares:

- Baseline review systems (average stars and recency-weighted stars).
- Proposal system (RBTS-style elicitation + Boomerang priority allocation).

The output must include reproducible quantitative comparisons and plots that test truthfulness, welfare, robustness, and participation dynamics.

## Scope for Phase 1

- Use synthetic data only (no external dataset dependency).
- Use binary private signals (`recommend` / `do_not_recommend`) as the core elicitation primitive.
- Simulate strategic and non-strategic diner behavior.
- Implement attack scenarios (fake review injection and collusion-like behavior).
- Produce publication-ready figures and machine-readable metrics.

Out of scope in Phase 1:

- Production UI.
- Real-time deployment concerns.
- Multi-valued rating elicitation.

Clarification:

- "Average stars" baseline in this phase is implemented as average of binary recommendation reports (equivalent to mean thumbs-up rate). No 1-5 star elicitation is used in Phase 1.

## Research Questions

1. Does the RBTS + Boomerang mechanism improve truthful reporting vs baseline systems?
2. Does it improve diner utility and total welfare under peak-slot scarcity?
3. How robust is it to attack behavior and prior misspecification?
4. How sensitive is it to small-sample restaurant cohorts and cognitive noise in prediction reports?

## Hypotheses

- H1: Honest diners achieve higher long-run utility under Boomerang than under baseline.
- H2: Report quality remains higher under attack in Boomerang vs baseline average-star ranking.
- H3: Boomerang gains are strongest when demand exceeds capacity and priority meaningfully changes allocation.
- H4: Mechanism performance degrades gracefully (not catastrophically) under prior misspecification and sparse cohorts.

## Simulation Architecture

## Module Layout

Recommended structure:

- `src/config.py`: central experiment and scenario configuration.
- `src/env.py`: latent restaurant quality, diner preferences, demand generation.
- `src/agents.py`: diner strategy policies (honest, lazy, strategic, attacker).
- `src/mechanisms/rbts.py`: score computation for elicitation layer.
- `src/mechanisms/boomerang.py`: priority update and scarce-slot allocation.
- `src/mechanisms/baselines.py`: baseline ranking/allocation rules.
- `src/attacks.py`: attack profile generators and scheduling.
- `src/simulate.py`: run one scenario for one mechanism.
- `src/experiments.py`: sweep parameters/seeds and save outputs.
- `src/metrics.py`: welfare, truth-alignment, robustness, participation metrics.
- `src/plots.py`: all figures.
- `run.py`: CLI entrypoint.
- `results/`: csv/json metrics and generated figures.

## Core State Variables

- Restaurant latent quality: `theta_r`.
- Diner true preference mapping: `v_i(r)`.
- Private observation signal: `s_i,r,t in {0,1}`.
- Report tuple: `(x_i,r,t, y_i,r,t)`.
- RBTS score: `iscore_i,r,t`.
- Diner priority: `pi_i,t`.
- Allocation outcome: `r_star_i,t` or null.
- Utility: `u_i,t = v_i(r_star_i,t) - c * review_indicator`.

## Per-Period Simulation Timeline (must be enforced)

For each period `t`, run in this order:

1. Diners decide whether to request a reservation and which restaurant to target.
2. Mechanism allocates scarce slots.
3. Allocated diners receive private signal from visited restaurant.
4. Diners decide whether to submit review.
5. Review reports are generated (`x`, `y`) according to strategy.
6. Scores are computed (or deferred if sparse cohort fallback triggers).
7. Priorities are updated.
8. Metrics/events for period `t` are logged.

This order prevents leakage (no same-period score influence on same-period allocation).

## Synthetic Environment Design

## Entity Counts (default)

- Diners: `n = 600`
- Restaurants: `m = 80`
- Time periods: `T = 120`
- Random seeds per scenario: `S = 20`

## Latent Quality and Demand

- Draw `theta_r` from a bimodal or skewed distribution to create quality heterogeneity.
- Create popularity tiers so a subset of restaurants is persistently over-demanded.
- Set peak-slot capacities `C_r` below demand for high-tier restaurants to preserve scarcity.

Implementation detail:

- Use fixed capacity by restaurant over time in Phase 1 unless a sensitivity scenario explicitly varies capacity.

## Signal Generation

- For each visit, draw private signal conditioned on restaurant quality:
  - `P(s=1 | theta_r)` increasing in `theta_r`.
- Include diner-level noise to model varied perception quality.

Default parameterization:

- `P(s=1 | theta_r, i) = clip(theta_r + eta_i, 0.02, 0.98)`, where `eta_i ~ Normal(0, sigma_signal)`.

## Strategy Types

- Honest: reports `x = s`, `y` near Bayesian posterior.
- Noisy honest: reports `x = s`, `y = posterior + epsilon`.
- Lazy: low participation probability unless strongly satisfied/dissatisfied.
- Strategic manipulator: chooses reports to boost own future allocation.
- Attackers:
  - Ballot stuffing (inflate target restaurant).
  - Bad mouthing (deflate competitor).
  - Camouflage (honest for warm-up, then attack).

Participation rule (applies to all strategy classes):

- At most one submitted review per diner per period (for the visited restaurant only).

## Mechanisms to Compare

## Baseline A: Mean Rating Ranker

- Restaurant score = mean of reported binary recommendations.
- Reservation priority independent of reviewer quality.
- Allocation at peak via random tie-break among requesters when oversubscribed.

## Baseline B: Recency-Weighted Mean

- Same as Baseline A but with exponential recency weighting for restaurant score.
- Still no reviewer-trust or boomerang incentive.

## Proposal: RBTS + Boomerang

- Elicitation score from RBTS-inspired two-term quadratic score.
- Per-review score bounded and nonnegative.
- Priority update with exponential decay:
  - Recursive implementation: `pi_i,t+1 = gamma * pi_i,t + scored_iscore_i,t`, with `pi_i,0 = pi0`.
  - Keep `scored_iscore_i,t = 0` when no scored review is available in period `t`.
- Peak-slot allocation by descending priority among requesters.

## Diner Request Policy (missing in many simulations; required here)

Diners need a rule for which restaurant to request each period:

- Honest/noisy/lazy diners: sample from softmax over expected utility estimate (`tau_choice` temperature).
- Strategic manipulators/attackers: same base rule, then optionally bias toward attack target when attack is active.

This keeps cross-mechanism demand generation comparable.

## Sparse Cohort Fallback Policy (must implement)

When same-restaurant reviewer pool is too small:

1. Same-restaurant peers if count >= 3.
2. Else pooled peers by restaurant cluster (e.g., quality/popularity bucket) if count >= 3.
3. Else hold review in pending queue and score once sufficient peers appear.

Record fallback usage rates as diagnostics.

Additional constraint:

- Peer/reference draws must be without replacement and must exclude reviewer `i`.

## Experiment Matrix

Run the following scenario families for all mechanisms:

1. Clean world (no attackers, calibrated prior).
2. Prior misspecification (agent prior shifted from data-generating process).
3. Cognitive-noise sweeps for prediction report (`sigma_y` low/med/high).
4. Sparse regime sweeps (many low-traffic restaurants).
5. Attack intensity sweeps (attacker share: 0%, 5%, 10%, 20%).
6. Cost-of-review sweeps (`c`) to test participation collapse thresholds.
7. Scarcity sweeps (capacity multiplier) to verify boomerang value disappears as scarcity relaxes.

Each family should vary one control variable while holding others fixed.

Default sweep grid:

- Seeds: 20
- `sigma_y`: `[0.02, 0.08, 0.16]`
- attacker share: `[0.00, 0.05, 0.10, 0.20]`
- review cost `c`: `[0.00, 0.02, 0.05, 0.10]`
- capacity multiplier: `[0.6, 0.8, 1.0, 1.2]`

## Metrics

Primary metrics:

- Welfare:
  - Mean diner utility per period.
  - Total social welfare over horizon.
- Allocation quality:
  - Mean latent quality of allocated restaurants by diner priority decile.
- Truth-alignment:
  - Report/signal match rate for honest-eligible agents.
  - Correlation between reports and latent quality.
- Participation:
  - Review submission rate overall and by strategy class.

Robustness metrics:

- Target-rank shift under attack.
- Welfare degradation (%) vs clean world.
- Mechanism sensitivity to misspecification (`delta` from calibrated prior).
- Fallback scoring frequency and impact.

Statistical comparison metrics:

- Paired seed-level difference in mean welfare (boomerang minus baseline).
- 95% bootstrap confidence interval for key deltas.

## Required Plots

At minimum produce:

1. Welfare vs time (mechanism comparison lines with confidence bands).
2. Allocation quality vs priority decile.
3. Attack intensity vs welfare drop.
4. Attack intensity vs target-rank shift.
5. Participation rate vs review cost.
6. Sensitivity heatmap: prior misspecification x cognitive noise -> welfare delta.
7. Sparse-cohort fallback rate over time.
8. Distribution of diner priorities by mechanism (end of horizon).
9. Seed-level welfare delta distribution (boomerang - baseline) as box/violin plot.

Use static images saved to `results/figures/` (`.png`).

## Reproducibility and Execution

## CLI Requirements

The runner should support:

- `python run.py --mechanism boomerang --scenario clean --seeds 20`
- `python run.py --all` (executes all matrix scenarios)
- `python run.py --plot-only` (rebuild figures from saved csv/json)

## Output Files

- `results/raw/*.csv`: episode-level records.
- `results/summary/*.csv`: aggregated metrics by mechanism/scenario/seed.
- `results/figures/*.png`: final plots.
- `results/manifest.json`: run metadata (commit hash, seed set, timestamp, config hash).

## Validation Checks (must pass before report claims)

- Monotonic allocation check: higher priority should not reduce expected allocation quality.
- Score bounds check: RBTS scores remain in expected range.
- Determinism check: fixed seed reproduces identical outputs.
- Null-behavior sanity check: with no scarcity, boomerang advantage should shrink.
- Queue integrity check: no diner receives multiple peak allocations in same period.
- Deferred-score integrity check: deferred reviews are either scored later or explicitly expired by policy.

## Implementation Plan (Stage-by-Stage)

Stage 0: Project skeleton and config

- Create module structure and CLI.
- Add typed config schema and seed manager.
- Add a simple dry-run test.
- Add event schema docs for `results/raw` and `results/summary`.

Stage 1: Environment and baselines

- Implement latent quality, demand, utilities.
- Implement Baseline A and B.
- Generate first welfare/time plots.
- Exit criterion: baseline runs all default seeds with deterministic replay check passing.

Stage 2: RBTS scoring + Boomerang allocation

- Implement per-review score, priority updates, and serial dictatorship.
- Add sparse-cohort fallback logic.
- Run clean-world comparisons.
- Exit criterion: all validation checks pass in clean world.

Stage 3: Strategic agents + attacks

- Add manipulator and attacker behavior models.
- Run attack-intensity sweeps and robustness plots.
- Exit criterion: target-rank shift and welfare-drop curves generated for all mechanisms.

Stage 4: Sensitivity and ablations

- Prior misspecification sweeps.
- Cognitive-noise sweeps.
- Cost-of-review and sparsity sweeps.
- Exit criterion: sensitivity heatmap and scarcity sanity-check plot generated.

Stage 5: Final packaging

- Regenerate all figures from persisted summaries.
- Produce concise findings table and claims cross-checked against metrics.
- Exit criterion: `--plot-only` reproduces full figure set from saved summaries.

## Claim Discipline

Allowed claims for Phase 1:

- Comparative simulation evidence under explicit assumptions.
- Sensitivity and robustness behavior in synthetic worlds.

Disallowed claims for Phase 1:

- Real-world causal proof of restaurant market performance.
- Product-level user behavior claims without field data.

## Immediate Next Implementation Steps

1. Set up code skeleton and CLI runner.
2. Implement environment + two baselines first.
3. Add metrics pipeline and plotting scaffolding early.
4. Integrate Boomerang after baseline verification.
5. Build experiments incrementally and log every stage in the specification report.

