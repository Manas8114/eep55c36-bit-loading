"""Select a bit-loading margin using simultaneous exact binomial bounds.

This procedure controls calibration-set selection over the entire margin grid
with a Bonferroni-adjusted Clopper--Pearson upper bound. Calibration seeds are
11000--11099, validation seeds 11100--11199, and the fresh final test is
12000--12999.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import matplotlib.pyplot as plt
from scipy.stats import beta

from run_margin_calibration import (
    _case, _evaluate_margin, _paired_comparisons, _summary, _write_csv,
)
from run_robust_experiments import GAP
from src.metrics import allocation_energy
from src.robust import allocate_cvar_greedy


ROOT = Path(__file__).resolve().parent
CALIBRATION_SEEDS = range(11000, 11100)
VALIDATION_SEEDS = range(11100, 11200)
TEST_SEEDS = range(12000, 13000)
MARGIN_GRID = np.round(np.arange(0.0, 1.0001, 0.02), 2)


def upper_bound(k, n, family_error, candidates):
    """One-sided Clopper--Pearson bound with Bonferroni over candidates."""
    if k == n:
        return 1.0
    tail = family_error / candidates
    return float(1.0 - tail ** (1.0 / n)) if k == 0 else float(beta.ppf(1.0 - tail, k + 1, n - k))


def calibrate(tones, rho, pilots, bmax, alpha, family_error, calibration_seeds,
              noise_color_db=0.0, delay_decay=2.0, noise_mean_var=0.1):
    n = len(calibration_seeds)
    raw, candidates = [], []
    for seed in calibration_seeds:
        case, budget, _ = _case(seed, tones, rho, pilots, bmax, scenarios=2,
                                noise_color_db=noise_color_db,
                                delay_decay=delay_decay,
                                noise_mean_var=noise_mean_var)
        for margin in MARGIN_GRID:
            raw.append(_evaluate_margin(case, budget, margin, bmax))
    for margin in MARGIN_GRID:
        rows = [r for r in raw if r["margin"] == float(margin)]
        violations = sum(int(r["over_budget"]) for r in rows)
        upper = upper_bound(violations, n, family_error, len(MARGIN_GRID))
        summary = _summary(rows, f"margin_{margin:.2f}")
        summary.update({
            "margin": float(margin),
            "calibration_violations": int(violations),
            "simultaneous_upper_bound": upper,
            "meets_target": int(upper <= alpha),
        })
        candidates.append(summary)
    feasible = [row for row in candidates if row["meets_target"]]
    if not feasible:
        raise RuntimeError("no margin meets the simultaneous risk target")
    # Highest mean bit utility among policies whose simultaneous upper bound
    # meets the risk target. The familywise bound covers data-dependent choice.
    selected = max(feasible, key=lambda row: (row["mean_bits"], -row["margin"]))
    return float(selected["margin"]), candidates, raw, selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", choices=("validation", "test"), default="validation")
    parser.add_argument("--risk-target", type=float, default=0.10)
    parser.add_argument("--family-error", type=float, default=0.05)
    parser.add_argument("--tones", type=int, default=64)
    parser.add_argument("--rho", type=float, default=10.0)
    parser.add_argument("--pilots", type=int, default=20)
    parser.add_argument("--bmax", type=int, default=15)
    parser.add_argument("--scenarios", type=int, default=128)
    parser.add_argument("--calibration-cases", type=int, default=100)
    parser.add_argument("--calibration-start", type=int, default=11000)
    parser.add_argument("--validation-start", type=int, default=11100)
    parser.add_argument("--test-start", type=int, default=12000)
    parser.add_argument("--calibration-noise-color-db", type=float, default=0.0)
    parser.add_argument("--calibration-noise-mean-var", type=float, default=0.1)
    parser.add_argument("--calibration-delay-decay", type=float, default=2.0)
    parser.add_argument("--validation-noise-mean-var", type=float, default=0.1)
    parser.add_argument("--validation-noise-color-db", type=float, default=0.0)
    parser.add_argument("--validation-delay-decay", type=float, default=2.0)
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "simultaneous_margin_calibration")
    args = parser.parse_args()
    if (not 0 < args.risk_target < 1 or not 0 < args.family_error < 1 or
            args.tones <= 0 or args.rho <= 0 or args.pilots <= 0 or
            args.bmax <= 0 or args.scenarios < 2 or args.calibration_cases < 2 or
            args.calibration_start < 0 or args.validation_start < 0 or args.test_start < 0 or
            not np.isfinite(args.calibration_noise_color_db) or args.calibration_noise_color_db < 0 or
            not np.isfinite(args.calibration_noise_mean_var) or args.calibration_noise_mean_var <= 0 or
            not np.isfinite(args.calibration_delay_decay) or args.calibration_delay_decay <= 0 or
            not np.isfinite(args.validation_noise_mean_var) or args.validation_noise_mean_var <= 0 or
            not np.isfinite(args.validation_noise_color_db) or
            args.validation_noise_color_db < 0 or
            not np.isfinite(args.validation_delay_decay) or
            args.validation_delay_decay <= 0):
        parser.error("invalid risk, sample, channel, or noise parameters")
    calibration_end = args.calibration_start + args.calibration_cases
    validation_end = args.validation_start + 100
    test_end = args.test_start + 1000
    if not (calibration_end <= args.validation_start or validation_end <= args.calibration_start):
        parser.error("calibration and validation seed ranges must be disjoint")
    if not (calibration_end <= args.test_start or test_end <= args.calibration_start):
        parser.error("calibration and test seed ranges must be disjoint")
    if not (validation_end <= args.test_start or test_end <= args.validation_start):
        parser.error("validation and test seed ranges must be disjoint")

    suffix = ""
    if (args.calibration_cases != 100 or args.calibration_start != 11000 or
            args.validation_start != 11100 or args.test_start != 12000 or
            args.calibration_noise_color_db != 0.0 or
            args.calibration_noise_mean_var != 0.1 or
            args.calibration_delay_decay != 2.0 or
            args.validation_noise_mean_var != 0.1):
        suffix = (f"_cal{args.calibration_start}n{args.calibration_cases}"
                  f"_val{args.validation_start}_test{args.test_start}"
                  f"_calnoise{args.calibration_noise_color_db:g}"
                  f"_calvar{args.calibration_noise_mean_var:g}"
                  f"_caldecay{args.calibration_delay_decay:g}"
                  f"_evalvar{args.validation_noise_mean_var:g}")
    run_dir = args.out / (f"N{args.tones}_b{args.bmax}_rho{args.rho:g}_p{args.pilots}"
                          f"_risk{args.risk_target:g}_family{args.family_error:g}"
                          f"_noise{args.validation_noise_color_db:g}"
                          f"_decay{args.validation_delay_decay:g}{suffix}")
    if args.cohort == "test" and (run_dir / "test_summary.csv").exists():
        parser.error(f"test cohort already evaluated at {run_dir}; use a new --out only for an explicitly documented rerun")

    calibration_seeds = range(args.calibration_start,
                              args.calibration_start + args.calibration_cases)
    validation_seeds = range(args.validation_start, args.validation_start + 100)
    test_seeds = range(args.test_start, args.test_start + 1000)
    margin, candidates, cal_raw, selected = calibrate(
        args.tones, args.rho, args.pilots, args.bmax,
        args.risk_target, args.family_error, calibration_seeds,
        args.calibration_noise_color_db, args.calibration_delay_decay,
        args.calibration_noise_mean_var)
    seeds = validation_seeds if args.cohort == "validation" else test_seeds
    _write_csv(run_dir / "calibration_candidates.csv", candidates)
    _write_csv(run_dir / "calibration_raw.csv", cal_raw)
    fig, axis = plt.subplots(figsize=(7.2, 4.5))
    margins = [row["margin"] for row in candidates]
    upper = [100.0 * row["simultaneous_upper_bound"] for row in candidates]
    bits = [row["mean_bits"] for row in candidates]
    axis.plot(margins, upper, marker="o", color="#a64035",
              label="Bonferroni-adjusted exact upper bound")
    axis.axhline(100.0 * args.risk_target, color="#a64035", linestyle="--",
                 linewidth=1, label=f"{args.risk_target:.0%} risk target")
    axis.set(xlabel="Planning margin", ylabel="Simultaneous upper risk bound (%)")
    axis.set_ylim(bottom=0)
    second = axis.twinx()
    second.plot(margins, bits, marker="s", color="#276c8b",
                label="Mean calibration bits")
    second.set_ylabel("Mean allocated bits")
    axis.axvline(margin, color="#444444", linestyle=":", linewidth=1.2,
                 label=f"Selected margin = {margin:.0%}")
    h1, l1 = axis.get_legend_handles_labels()
    h2, l2 = second.get_legend_handles_labels()
    axis.legend(h1 + h2, l1 + l2, loc="center right", fontsize=8, frameon=True)
    fig.tight_layout()
    fig.savefig(run_dir / "simultaneous_risk_utility.png", dpi=180)
    plt.close(fig)

    rows = []
    for seed in seeds:
        case, budget, scenarios = _case(
            seed, args.tones, args.rho, args.pilots, args.bmax, args.scenarios,
            args.validation_noise_color_db, args.validation_delay_decay,
            args.validation_noise_mean_var)
        for method, policy_margin in (("simultaneous_margin", margin),
                                      ("smooth_5pct_margin", 0.05)):
            row = _evaluate_margin(case, budget, policy_margin, args.bmax)
            row["method"] = method
            rows.append(row)
        cvar = allocate_cvar_greedy(scenarios, budget, GAP, args.bmax, confidence=0.99)
        energy = allocation_energy(cvar.bits, case.g_true, GAP)
        overspend = max(0.0, energy - budget) / budget
        rows.append({
            "seed": seed,
            "method": "cvar_greedy_q99",
            "margin": "",
            "bits": int(cvar.bits.sum()),
            "true_energy": energy,
            "true_overspend_fraction": overspend,
            "over_budget": int(overspend > 0.0),
        })

    methods = ("simultaneous_margin", "smooth_5pct_margin", "cvar_greedy_q99")
    summaries = [_summary([r for r in rows if r["method"] == method], method)
                 for method in methods]
    _write_csv(run_dir / f"{args.cohort}_raw.csv", rows)
    _write_csv(run_dir / f"{args.cohort}_summary.csv", summaries)
    _write_csv(run_dir / f"{args.cohort}_paired_comparisons.csv",
               _paired_comparisons(rows))
    config = {
        "method": "familywise simultaneous exact binomial risk screening",
        "risk_target": args.risk_target,
        "family_error_probability": args.family_error,
        "grid_size": len(MARGIN_GRID),
        "selected_margin": margin,
        "selected_calibration_violations": selected["calibration_violations"],
        "selected_simultaneous_upper_bound": selected["simultaneous_upper_bound"],
        "calibration_seeds": list(calibration_seeds),
        "calibration_cases": args.calibration_cases,
        "evaluation_cohort": args.cohort,
        "evaluation_seeds": list(seeds),
        "margin_grid": MARGIN_GRID.tolist(),
        "calibration_noise_color_db": args.calibration_noise_color_db,
        "calibration_noise_mean_var": args.calibration_noise_mean_var,
        "calibration_delay_decay": args.calibration_delay_decay,
        "validation_noise_color_db": args.validation_noise_color_db,
        "validation_noise_mean_var": args.validation_noise_mean_var,
        "validation_delay_decay": args.validation_delay_decay,
        "tones": args.tones,
        "rho": args.rho,
        "energy_budget": args.tones * args.rho,
        "pilots": args.pilots,
        "bmax": args.bmax,
        "posterior_scenarios": args.scenarios,
        "cvar_confidence": 0.99,
        "gap_db": 9.8,
        "python": sys.version,
        "numpy": np.__version__,
        "guarantee_scope": "with familywise confidence at least 1-family_error over calibration data, selected fixed-margin policy has risk <= target under the same iid synthetic distribution; no shift guarantee",
        "source_script": "run_simultaneous_margin_calibration.py",
    }
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "run_config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    print(f"selected margin={margin:.2f}; calibration violations="
          f"{selected['calibration_violations']}/{len(CALIBRATION_SEEDS)}; "
          f"simultaneous upper bound={selected['simultaneous_upper_bound']:.3f}")
    for summary in summaries:
        print("{method:24s} bits={mean_bits:7.1f} over={over_budget_cases:4d}/{cases:<4d} "
              "CI=[{over_budget_wilson95_low:.3f},{over_budget_wilson95_high:.3f}] "
              "mean-over={mean_overspend_pct:.3f}%".format(**summary))
    print(f"saved calibration and {args.cohort} results under {run_dir}")


if __name__ == "__main__":
    main()
