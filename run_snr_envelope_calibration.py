"""Calibrate one margin with simultaneous risk bounds across SNR strata.

Each declared noise-variance stratum receives an exact binomial upper bound.
Bonferroni correction covers every margin-by-stratum pair, so the selected
margin meets the target in every calibration stratum with familywise
confidence, provided future frames are iid within each declared stratum.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

from run_margin_calibration import _case, _evaluate_margin, _summary, _write_csv
from run_simultaneous_margin_calibration import MARGIN_GRID, upper_bound
from run_robust_experiments import GAP
from src.metrics import allocation_energy
from src.robust import allocate_cvar_greedy


ROOT = Path(__file__).resolve().parent


def calibrate_envelope(tones, rho, pilots, bmax, scenarios, seeds, noise_vars,
                       alpha, family_error, noise_color_db=0.0, delay_decay=2.0):
    raw = []
    strata = []
    for noise_var in noise_vars:
        candidate_rows = []
        for seed in seeds:
            case, budget, _ = _case(seed, tones, rho, pilots, bmax,
                                    scenarios=2, noise_color_db=noise_color_db,
                                    delay_decay=delay_decay,
                                    noise_mean_var=noise_var)
            for margin in MARGIN_GRID:
                row = _evaluate_margin(case, budget, float(margin), bmax)
                row["noise_mean_var"] = noise_var
                raw.append(row)
                candidate_rows.append(row)
        strata.append((noise_var, candidate_rows))

    candidates = []
    correction_count = len(MARGIN_GRID) * len(strata)
    for margin in MARGIN_GRID:
        per_stratum = []
        for noise_var, rows in strata:
            selected = [row for row in rows if row["margin"] == float(margin)]
            violations = sum(int(row["over_budget"]) for row in selected)
            bound = upper_bound(violations, len(seeds), family_error,
                                correction_count)
            summary = _summary(selected, f"var_{noise_var:g}_margin_{margin:.2f}")
            per_stratum.append({
                "noise_mean_var": noise_var,
                "calibration_violations": violations,
                "simultaneous_upper_bound": bound,
                "mean_bits": summary["mean_bits"],
            })
        feasible = all(item["simultaneous_upper_bound"] <= alpha
                       for item in per_stratum)
        candidates.append({
            "margin": float(margin),
            "meets_all_strata": int(feasible),
            "worst_stratum_upper_bound": max(
                item["simultaneous_upper_bound"] for item in per_stratum),
            "mean_bits_across_strata": float(np.mean(
                [item["mean_bits"] for item in per_stratum])),
            "strata": json.dumps(per_stratum, sort_keys=True),
        })
    feasible = [row for row in candidates if row["meets_all_strata"]]
    if not feasible:
        raise RuntimeError("no candidate meets the simultaneous risk target in every SNR stratum")
    chosen = max(feasible, key=lambda row: (row["mean_bits_across_strata"],
                                            -row["margin"]))
    return chosen, candidates, raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", choices=("validation", "test"), default="validation")
    parser.add_argument("--noise-vars", default="0.1,0.2,0.3",
                        help="comma-separated evaluation/calibration noise variances")
    parser.add_argument("--calibration-start", type=int, default=18000)
    parser.add_argument("--calibration-cases", type=int, default=100)
    parser.add_argument("--validation-start", type=int, default=18200)
    parser.add_argument("--test-start", type=int, default=19000)
    parser.add_argument("--risk-target", type=float, default=0.10)
    parser.add_argument("--family-error", type=float, default=0.05)
    parser.add_argument("--tones", type=int, default=64)
    parser.add_argument("--rho", type=float, default=10.0)
    parser.add_argument("--pilots", type=int, default=20)
    parser.add_argument("--bmax", type=int, default=15)
    parser.add_argument("--scenarios", type=int, default=128)
    parser.add_argument("--noise-color-db", type=float, default=0.0)
    parser.add_argument("--delay-decay", type=float, default=2.0)
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "snr_envelope_calibration")
    args = parser.parse_args()
    try:
        noise_vars = [float(value) for value in args.noise_vars.split(",")]
    except ValueError:
        parser.error("--noise-vars must be comma-separated positive numbers")
    if (not noise_vars or any(not np.isfinite(value) or value <= 0 for value in noise_vars)
            or len(set(noise_vars)) != len(noise_vars)):
        parser.error("--noise-vars must contain unique positive finite values")
    if not 0 < args.risk_target < 1 or not 0 < args.family_error < 1:
        parser.error("risk target and family error must be in (0, 1)")
    cal_end = args.calibration_start + args.calibration_cases
    eval_start = args.validation_start if args.cohort == "validation" else args.test_start
    eval_end = eval_start + (100 if args.cohort == "validation" else 1000)
    if args.calibration_cases < 2 or args.calibration_start < 0 or eval_start < 0:
        parser.error("seed and sample counts must be nonnegative and calibration >= 2")
    if not (cal_end <= eval_start or eval_end <= args.calibration_start):
        parser.error("calibration and evaluation seed ranges must be disjoint")

    run_dir = args.out / (f"N{args.tones}_p{args.pilots}_vars{'-'.join(f'{v:g}' for v in noise_vars)}"
                          f"_cal{args.calibration_start}n{args.calibration_cases}")
    if args.cohort == "test" and (run_dir / "test_summary.csv").exists():
        parser.error(f"test cohort already exists at {run_dir}; choose a new --out for a documented rerun")
    seeds = range(args.calibration_start, cal_end)
    selected, candidates, raw = calibrate_envelope(
        args.tones, args.rho, args.pilots, args.bmax, args.scenarios, seeds,
        noise_vars, args.risk_target, args.family_error,
        args.noise_color_db, args.delay_decay)
    margin = selected["margin"]
    evaluation_seeds = range(eval_start, eval_end)
    rows = []
    for noise_var in noise_vars:
        for seed in evaluation_seeds:
            case, budget, scenarios = _case(
                seed, args.tones, args.rho, args.pilots, args.bmax,
                args.scenarios, args.noise_color_db, args.delay_decay,
                noise_var)
            for method, policy_margin in (("envelope_margin", margin),
                                          ("smooth_5pct_margin", 0.05)):
                row = _evaluate_margin(case, budget, policy_margin, args.bmax)
                row.update(method=method, noise_mean_var=noise_var)
                rows.append(row)
            cvar = allocate_cvar_greedy(scenarios, budget, GAP, args.bmax,
                                        confidence=0.99)
            excess = max(0.0, allocation_energy(cvar.bits, case.g_true, GAP)
                         - budget) / budget
            rows.append({"seed": seed, "method": "cvar_greedy_q99",
                         "noise_mean_var": noise_var, "margin": "",
                         "bits": int(cvar.bits.sum()),
                         "true_overspend_fraction": excess,
                         "over_budget": int(excess > 0)})
    summaries = []
    for noise_var in noise_vars:
        for method in ("envelope_margin", "smooth_5pct_margin", "cvar_greedy_q99"):
            subset = [row for row in rows if row["noise_mean_var"] == noise_var
                      and row["method"] == method]
            summary = _summary(subset, method)
            summary["noise_mean_var"] = noise_var
            summaries.append(summary)
    run_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(run_dir / "calibration_candidates.csv", candidates)
    _write_csv(run_dir / "calibration_raw.csv", raw)
    _write_csv(run_dir / f"{args.cohort}_raw.csv", rows)
    _write_csv(run_dir / f"{args.cohort}_summary.csv", summaries)
    config = vars(args).copy()
    config["out"] = str(args.out)
    config.update(selected_margin=margin,
                  selected_worst_stratum_upper_bound=selected["worst_stratum_upper_bound"],
                  calibration_seeds=list(seeds), evaluation_seeds=list(evaluation_seeds),
                  noise_variances=noise_vars,
                  guarantee_scope="familywise confidence over candidate margins and declared noise strata; valid only within each iid synthetic stratum")
    (run_dir / "run_config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    print(f"selected margin={margin:.2f}; worst stratum upper bound="
          f"{selected['worst_stratum_upper_bound']:.3f}; saved {args.cohort} under {run_dir}")
    for summary in summaries:
        print("var={noise_mean_var:g} {method:20s} violations={over_budget_cases}/{cases} "
              "CI=[{over_budget_wilson95_low:.3f},{over_budget_wilson95_high:.3f}] "
              "mean_bits={mean_bits:.1f}".format(**summary))


if __name__ == "__main__":
    main()
