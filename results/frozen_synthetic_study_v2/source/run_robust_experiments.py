"""Evaluate risk-aware bit loading on synthetic held-out channel realizations.

Examples (run once from the repository root):
    python run_robust_experiments.py --cohort validation --cases 20
    python run_robust_experiments.py --cohort test --cases 1000 --scenarios 256

The test cohort is disjoint from all earlier project cohorts. Freeze method
settings before using it for a paper result. All channels remain synthetic.
"""
import argparse
import csv
import json
import platform
from pathlib import Path
import sys

import numpy as np

from src.baseline import allocate_scan
from src.data import colored_noise_var, make_loading_case
from src.metrics import allocation_energy, mean_ci95, wilson_ci95
from src.robust import (allocate_cvar_exact_small, allocate_cvar_greedy,
                        allocate_cvar_milp, posterior_gain_scenarios)


ROOT = Path(__file__).resolve().parent
VALIDATION_SEEDS = range(4000, 4200)
TEST_SEEDS = range(5000, 6000)
GAP = 10.0 ** (9.8 / 10.0)
BMAX = 15


def _write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _allocation_rows(case, energy_budget, scenarios, confidence, bmax,
                     exact_small_benchmark=False, milp_benchmark=False,
                     solver_time_limit=60.0):
    robust = allocate_cvar_greedy(
        scenarios, energy_budget, GAP, bmax, confidence=confidence)
    oracle = allocate_scan(case.g_true, energy_budget, GAP, bmax)
    methods = {
        "plug_in": (allocate_scan(case.g_hat, energy_budget, GAP, bmax), None, None),
        "pooled_debiased": (allocate_scan(case.g_hat_deb_pool, energy_budget,
                                           GAP, bmax), None, None),
        "smooth_5pct_margin": (allocate_scan(case.g_hat_deb_smooth,
                                               energy_budget * 0.95, GAP, bmax),
                                None, None),
        "cvar_greedy": (robust, robust.energy_used, robust.risk_energy),
        "oracle_reference": (oracle, None, None),
    }
    exact = None
    if exact_small_benchmark:
        exact = allocate_cvar_exact_small(
            scenarios, energy_budget, GAP, bmax, confidence=confidence)
        methods["cvar_exact_empirical"] = (exact, exact.energy_used, exact.risk_energy)
    milp_result = None
    if milp_benchmark:
        milp_result = allocate_cvar_milp(
            scenarios, energy_budget, GAP, bmax, confidence=confidence,
            time_limit=solver_time_limit)
        methods["cvar_milp_empirical"] = (
            milp_result.allocation, milp_result.allocation.energy_used,
            milp_result.allocation.risk_energy)
    rows = []
    for method, (allocation, predicted_mean, predicted_risk) in methods.items():
        true_energy = allocation_energy(allocation.bits, case.g_true, GAP)
        overspend = max(0.0, true_energy - energy_budget) / energy_budget
        rows.append({
            "seed": case.seed,
            "method": method,
            "bits": int(allocation.bits.sum()),
            "oracle_bit_gap": int(oracle.bits.sum() - allocation.bits.sum()),
            "empirical_cvar_opt_bit_gap": (
                "" if exact is None else int(exact.bits.sum() - allocation.bits.sum())),
            "milp_optimal": "" if milp_result is None else int(milp_result.optimal),
            "milp_gap": "" if milp_result is None else milp_result.mip_gap,
            "milp_status": "" if milp_result is None else milp_result.status,
            "true_energy": true_energy,
            "true_overspend_fraction": overspend,
            "over_budget": int(overspend > 0.0),
            "predicted_mean_energy": "" if predicted_mean is None else predicted_mean,
            "predicted_cvar_energy": "" if predicted_risk is None else predicted_risk,
            "cvar_confidence": confidence if method in {
                "cvar_greedy", "cvar_exact_empirical", "cvar_milp_empirical"} else "",
        })
    return rows


def _summarize(rows):
    grouped = {}
    for row in rows:
        grouped.setdefault(row["method"], []).append(row)
    summaries = []
    for method, group in grouped.items():
        overspends = np.asarray([float(r["true_overspend_fraction"]) for r in group])
        bits = np.asarray([int(r["bits"]) for r in group])
        gaps = np.asarray([int(r["oracle_bit_gap"]) for r in group])
        mean_bits, bits_low, bits_high = mean_ci95(bits)
        mean_over, over_low, over_high = mean_ci95(overspends)
        mean_gap, gap_low, gap_high = mean_ci95(gaps)
        exact_gaps = [int(r["empirical_cvar_opt_bit_gap"]) for r in group
                      if r["empirical_cvar_opt_bit_gap"] != ""]
        solver_gaps = [float(r["milp_gap"]) for r in group if r["milp_gap"] != ""]
        k, n = int(sum(int(r["over_budget"]) for r in group)), len(group)
        low, high = wilson_ci95(k, n)
        summaries.append({
            "method": method,
            "cases": n,
            "over_budget_cases": k,
            "over_budget_rate": k / n,
            "over_budget_wilson95_low": low,
            "over_budget_wilson95_high": high,
            "mean_overspend_pct": float(100.0 * mean_over),
            "p95_overspend_pct": float(100.0 * np.quantile(overspends, 0.95)),
            "max_overspend_pct": float(100.0 * overspends.max()),
            "mean_bits": mean_bits,
            "mean_bits_ci95_low": bits_low,
            "mean_bits_ci95_high": bits_high,
            "mean_overspend_ci95_low_pct": 100.0 * over_low,
            "mean_overspend_ci95_high_pct": 100.0 * over_high,
            "mean_oracle_bit_gap": mean_gap,
            "mean_oracle_bit_gap_ci95_low": gap_low,
            "mean_oracle_bit_gap_ci95_high": gap_high,
            "mean_empirical_cvar_opt_bit_gap": (
                "" if not exact_gaps else float(np.mean(exact_gaps))),
            "milp_optimal_cases": sum(int(r["milp_optimal"]) for r in group
                                       if r["milp_optimal"] != ""),
            "mean_milp_gap": "" if not solver_gaps else float(np.mean(solver_gaps)),
        })
    return summaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", choices=["validation", "test"], default="validation")
    parser.add_argument("--cases", type=int, default=20,
                        help="number of seeded cases (max 200 validation / 1000 test)")
    parser.add_argument("--tones", type=int, default=64)
    parser.add_argument("--rho", type=float, default=10.0,
                        help="energy budget per tone")
    parser.add_argument("--pilots", type=int, default=20)
    parser.add_argument("--bmax", type=int, default=BMAX)
    parser.add_argument("--scenarios", type=int, default=128)
    parser.add_argument("--confidence", type=float, default=0.99,
                        help="upper-tail CVaR confidence level")
    parser.add_argument("--noise-color-db", type=float, default=0.0,
                        help="colored-noise dynamic range; 0 selects white noise")
    parser.add_argument("--true-delay-decay", type=float, default=2.0,
                        help="true channel tap decay; posterior assumes 2.0")
    parser.add_argument("--exact-small-benchmark", action="store_true",
                        help="compare with exhaustive empirical-CVaR optimum (requires tones <= 6, bmax <= 4)")
    parser.add_argument("--milp-benchmark", action="store_true",
                        help="compare with SciPy/HiGHS mixed-integer CVaR optimum (can be slow)")
    parser.add_argument("--solver-time-limit", type=float, default=60.0,
                        help="per-case MILP time limit in seconds")
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "robust")
    args = parser.parse_args()

    seeds = VALIDATION_SEEDS if args.cohort == "validation" else TEST_SEEDS
    if args.cases < 2 or args.cases > len(seeds):
        parser.error(f"--cases must be between 2 and {len(seeds)} for {args.cohort}")
    if args.tones <= 0 or args.rho <= 0 or args.pilots <= 0 or args.scenarios < 2:
        parser.error("tones, rho, pilots, and scenarios must be positive (scenarios >= 2)")
    if args.bmax <= 0:
        parser.error("bmax must be positive")
    if args.exact_small_benchmark and (args.tones > 6 or args.bmax > 4):
        parser.error("--exact-small-benchmark requires --tones <= 6 and --bmax <= 4")
    if args.milp_benchmark and (not np.isfinite(args.solver_time_limit) or
                                args.solver_time_limit <= 0):
        parser.error("solver time limit must be finite and positive")
    if (not np.isfinite(args.confidence) or not 0.0 < args.confidence < 1.0 or
            not np.isfinite(args.true_delay_decay) or args.true_delay_decay <= 0 or
            not np.isfinite(args.rho) or not np.isfinite(args.noise_color_db) or
            args.noise_color_db < 0):
        parser.error("confidence must be in (0, 1) and true delay decay must be positive")

    rows = []
    color_ratio = 10.0 ** (args.noise_color_db / 10.0) if args.noise_color_db else 1.0
    for offset, seed in enumerate(list(seeds)[:args.cases]):
        noise_var = (colored_noise_var(seed, args.tones, ratio=color_ratio)
                     if args.noise_color_db else 0.1)
        case = make_loading_case(
            seed, tones=args.tones, pilots=args.pilots, noise_var=noise_var,
            delay_decay=args.true_delay_decay, smooth_k=5)
        # Scenario RNG is independently derived per channel realization so
        # adding/reordering cases cannot change an existing case's scenarios.
        scenarios = posterior_gain_scenarios(
            case, n_scenarios=args.scenarios, seed=100_000 + seed,
            assumed_delay_decay=2.0)
        rows.extend(_allocation_rows(case, args.rho * args.tones,
                                     scenarios, args.confidence, args.bmax,
                                     args.exact_small_benchmark,
                                     args.milp_benchmark, args.solver_time_limit))
        if (offset + 1) % 10 == 0 or offset + 1 == args.cases:
            print(f"evaluated {offset + 1}/{args.cases} cases")

    summaries = _summarize(rows)
    label = (f"N{args.tones}_b{args.bmax}_rho{args.rho:g}_p{args.pilots}"
             f"_noise{args.noise_color_db:g}_decay{args.true_delay_decay:g}"
             f"_q{args.confidence:g}")
    if args.exact_small_benchmark:
        label += "_exact"
    if args.milp_benchmark:
        label += "_milp"
    run_dir = args.out / label / args.cohort
    _write_csv(run_dir / f"{args.cohort}_raw.csv", rows)
    _write_csv(run_dir / f"{args.cohort}_summary.csv", summaries)
    config = {
        "cohort": args.cohort,
        "seeds": list(seeds)[:args.cases],
        "cases": args.cases,
        "tones": args.tones,
        "rho": args.rho,
        "energy_budget": args.rho * args.tones,
        "pilots": args.pilots,
        "bmax": args.bmax,
        "posterior_scenarios": args.scenarios,
        "exact_small_benchmark": args.exact_small_benchmark,
        "milp_benchmark": args.milp_benchmark,
        "solver_time_limit_seconds": args.solver_time_limit,
        "cvar_confidence": args.confidence,
        "posterior_channel_noise_treatment": (
            "channel posterior uses plug-in variance_hat; noise variance is sampled separately"),
        "noise_color_db": args.noise_color_db,
        "true_delay_decay": args.true_delay_decay,
        "posterior_assumed_delay_decay": 2.0,
        "gap_db": 9.8,
        "gap_linear": GAP,
        "scenario_seed_rule": "100000 + channel seed",
        "python": sys.version,
        "numpy": np.__version__,
        "platform": platform.platform(),
    }
    run_dir.mkdir(parents=True, exist_ok=True)
    with (run_dir / "run_config.json").open("w", encoding="utf-8") as handle:
        json.dump(config, handle, indent=2)
    print(f"saved paired records, summary, and run config under {run_dir}")
    for summary in summaries:
        print("{method:22s} bits={mean_bits:7.1f}  over={over_budget_cases:4d}/{cases:<4d} "
              "CI=[{over_budget_wilson95_low:.3f},{over_budget_wilson95_high:.3f}] "
              "mean-over={mean_overspend_pct:.3f}%  gap={mean_oracle_bit_gap:.1f}".format(**summary))


if __name__ == "__main__":
    main()
