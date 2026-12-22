"""Calibrate a smooth-estimate planning margin, then evaluate on separate seeds.

Calibration uses seeds 4000--4099. Validation uses 4100--4199. The reserved
final test cohort 5000--5999 is never read by this script.
"""
import argparse
import csv
import json
from pathlib import Path
import platform
import sys

import numpy as np
import matplotlib.pyplot as plt

from src.baseline import allocate_scan
from src.data import colored_noise_var, make_loading_case
from src.metrics import allocation_energy, mean_ci95, wilson_ci95
from src.robust import allocate_cvar_greedy, posterior_gain_scenarios


ROOT = Path(__file__).resolve().parent
CALIBRATION_SEEDS = range(4000, 4100)
VALIDATION_SEEDS = range(4100, 4200)
TEST_SEEDS = range(5000, 6000)
GAP = 10.0 ** (9.8 / 10.0)
MARGIN_GRID = np.round(np.arange(0.0, 0.5001, 0.02), 2)


def _case(seed, tones, rho, pilots, bmax, scenarios, noise_color_db=0.0,
          delay_decay=2.0, noise_mean_var=0.1):
    noise = (colored_noise_var(seed, tones, ratio=10.0 ** (noise_color_db / 10.0),
                               mean_var=noise_mean_var)
             if noise_color_db else noise_mean_var)
    case = make_loading_case(seed, tones=tones, pilots=pilots, smooth_k=5,
                             noise_var=noise, delay_decay=delay_decay)
    budget = rho * tones
    posterior = posterior_gain_scenarios(
        case, n_scenarios=scenarios, seed=100_000 + seed,
        assumed_delay_decay=2.0)
    return case, budget, posterior


def _evaluate_margin(case, budget, margin, bmax):
    alloc = allocate_scan(case.g_hat_deb_smooth, budget * (1.0 - margin), GAP, bmax)
    true_energy = allocation_energy(alloc.bits, case.g_true, GAP)
    excess = max(0.0, true_energy - budget) / budget
    return {
        "seed": case.seed,
        "margin": float(margin),
        "bits": int(alloc.bits.sum()),
        "true_energy": true_energy,
        "true_overspend_fraction": excess,
        "over_budget": int(excess > 0.0),
    }


def _summary(rows, label):
    bits = np.asarray([int(row["bits"]) for row in rows])
    overspend = np.asarray([float(row["true_overspend_fraction"]) for row in rows])
    k, n = sum(int(row["over_budget"]) for row in rows), len(rows)
    low, high = wilson_ci95(k, n)
    mean_bits, bits_low, bits_high = mean_ci95(bits)
    mean_over, over_low, over_high = mean_ci95(overspend)
    return {
        "method": label,
        "cases": n,
        "over_budget_cases": int(k),
        "over_budget_rate": k / n,
        "over_budget_wilson95_low": low,
        "over_budget_wilson95_high": high,
        "mean_bits": mean_bits,
        "mean_bits_ci95_low": bits_low,
        "mean_bits_ci95_high": bits_high,
        "mean_overspend_pct": float(100.0 * mean_over),
        "mean_overspend_ci95_low_pct": float(100.0 * over_low),
        "mean_overspend_ci95_high_pct": float(100.0 * over_high),
        "p95_overspend_pct": float(100.0 * np.quantile(overspend, 0.95)),
        "max_overspend_pct": float(100.0 * overspend.max()),
    }


def _paired_comparisons(rows):
    grouped = {}
    for row in rows:
        grouped.setdefault(row["method"], {})[int(row["seed"])] = row
    comparisons = []
    methods = sorted(grouped)
    for i, method in enumerate(methods):
        for reference_method in methods[i + 1:]:
            by_seed, reference = grouped[method], grouped[reference_method]
            common = sorted(set(reference) & set(by_seed))
            bit_diff = np.asarray([int(by_seed[s]["bits"]) -
                                   int(reference[s]["bits"]) for s in common])
            risk_diff = np.asarray([int(by_seed[s]["over_budget"]) -
                                    int(reference[s]["over_budget"]) for s in common])
            mean_bits, bit_low, bit_high = mean_ci95(bit_diff)
            mean_risk, risk_low, risk_high = mean_ci95(risk_diff)
            comparisons.append({
                "method_vs_reference": f"{method}_vs_{reference_method}",
                "paired_cases": len(common),
                "mean_bit_difference": mean_bits,
                "mean_bit_difference_ci95_low": bit_low,
                "mean_bit_difference_ci95_high": bit_high,
                "mean_violation_risk_difference": mean_risk,
                "mean_violation_risk_difference_ci95_low": risk_low,
                "mean_violation_risk_difference_ci95_high": risk_high,
                "method_only_violations": sum(
                    int(by_seed[s]["over_budget"]) == 1 and
                    int(reference[s]["over_budget"]) == 0 for s in common),
                "reference_only_violations": sum(
                    int(by_seed[s]["over_budget"]) == 0 and
                    int(reference[s]["over_budget"]) == 1 for s in common),
            })
    return comparisons


def _write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _calibration_rows(tones, rho, pilots, bmax):
    candidate_rows = []
    case_rows = []
    for seed in CALIBRATION_SEEDS:
        case = make_loading_case(seed, tones=tones, pilots=pilots, smooth_k=5)
        budget = rho * tones
        for margin in MARGIN_GRID:
            case_rows.append(_evaluate_margin(case, budget, margin, bmax))
    for margin in MARGIN_GRID:
        rows = [row for row in case_rows if row["margin"] == float(margin)]
        summary = _summary(rows, f"smooth_margin_{margin:.2f}")
        summary["margin"] = float(margin)
        summary["meets_calibration_risk_target"] = int(
            summary["over_budget_wilson95_high"] <= 0.10)
        candidate_rows.append(summary)
    feasible = [row for row in candidate_rows if row["meets_calibration_risk_target"]]
    if feasible:
        # Select the highest mean bit yield among candidates whose 95% Wilson
        # upper bound is at most 10% on calibration data. Ties prefer less margin.
        chosen = max(feasible, key=lambda row: (row["mean_bits"], -row["margin"]))
    else:
        # Prespecified fallback: minimize the empirical upper confidence bound,
        # then maximize bits. This is a calibration outcome, not a guarantee.
        chosen = min(candidate_rows,
                     key=lambda row: (row["over_budget_wilson95_high"], -row["mean_bits"]))
    return float(chosen["margin"]), candidate_rows, case_rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tones", type=int, default=64)
    parser.add_argument("--rho", type=float, default=10.0)
    parser.add_argument("--pilots", type=int, default=20)
    parser.add_argument("--bmax", type=int, default=15)
    parser.add_argument("--scenarios", type=int, default=128)
    parser.add_argument("--cohort", choices=("validation", "test"), default="validation",
                        help="test opens the reserved 5000--5999 cohort once under frozen settings")
    parser.add_argument("--validation-noise-color-db", type=float, default=0.0,
                        help="validation noise dynamic range; calibration remains white-noise")
    parser.add_argument("--validation-delay-decay", type=float, default=2.0,
                        help="validation channel tap decay; calibration assumes 2.0")
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "margin_calibration")
    args = parser.parse_args()
    if (args.tones <= 0 or args.rho <= 0 or args.pilots <= 0 or args.bmax <= 0 or
            args.scenarios < 2 or args.validation_noise_color_db < 0 or
            args.validation_delay_decay <= 0 or
            not np.isfinite(args.validation_noise_color_db) or
            not np.isfinite(args.validation_delay_decay)):
        parser.error("tones, rho, pilots, bmax must be positive and scenarios >= 2")

    run_dir = args.out / (f"N{args.tones}_b{args.bmax}_rho{args.rho:g}_p{args.pilots}"
                          f"_valnoise{args.validation_noise_color_db:g}"
                          f"_valdecay{args.validation_delay_decay:g}")
    if args.cohort == "test" and (run_dir / "test_summary.csv").exists():
        parser.error(f"test cohort already evaluated at {run_dir}; choose a new --out only for an explicitly documented rerun")

    margin, cal_summaries, cal_raw = _calibration_rows(
        args.tones, args.rho, args.pilots, args.bmax)
    eval_seeds = VALIDATION_SEEDS if args.cohort == "validation" else TEST_SEEDS
    _write_csv(run_dir / "calibration_candidates.csv", cal_summaries)
    _write_csv(run_dir / "calibration_raw.csv", cal_raw)
    fig, axis = plt.subplots(figsize=(7.2, 4.5))
    margins = [row["margin"] for row in cal_summaries]
    risk_upper = [100.0 * row["over_budget_wilson95_high"] for row in cal_summaries]
    mean_bits = [row["mean_bits"] for row in cal_summaries]
    axis.plot(margins, risk_upper, marker="o", color="#b33b32",
              label="Calibration 95% Wilson upper bound")
    axis.axhline(10.0, color="#b33b32", linestyle="--", linewidth=1,
                 label="10% screening target")
    axis.set(xlabel="Planning margin", ylabel="Upper bound on violation rate (%)")
    axis.set_ylim(bottom=0)
    second = axis.twinx()
    second.plot(margins, mean_bits, marker="s", color="#246a8d",
                label="Mean allocated bits")
    second.set_ylabel("Mean allocated bits")
    axis.axvline(margin, color="#444444", linestyle=":", linewidth=1.2,
                 label=f"Selected margin = {margin:.0%}")
    handles_a, labels_a = axis.get_legend_handles_labels()
    handles_b, labels_b = second.get_legend_handles_labels()
    axis.legend(handles_a + handles_b, labels_a + labels_b, loc="center right",
                fontsize=8, frameon=True)
    fig.tight_layout()
    fig.savefig(run_dir / "calibration_tradeoff.png", dpi=180)
    plt.close(fig)

    val_rows = []
    for seed in eval_seeds:
        case, budget, posterior = _case(
            seed, args.tones, args.rho, args.pilots, args.bmax, args.scenarios,
            args.validation_noise_color_db, args.validation_delay_decay)
        calibrated = _evaluate_margin(case, budget, margin, args.bmax)
        calibrated["method"] = "calibrated_smooth_margin"
        val_rows.append(calibrated)
        fixed = _evaluate_margin(case, budget, 0.05, args.bmax)
        fixed["method"] = "smooth_5pct_margin"
        val_rows.append(fixed)
        cvar = allocate_cvar_greedy(posterior, budget, GAP, args.bmax, confidence=0.99)
        true_energy = allocation_energy(cvar.bits, case.g_true, GAP)
        over = max(0.0, true_energy - budget) / budget
        val_rows.append({
            "seed": seed,
            "method": "cvar_greedy_q99",
            "margin": "",
            "bits": int(cvar.bits.sum()),
            "true_energy": true_energy,
            "true_overspend_fraction": over,
            "over_budget": int(over > 0.0),
        })

    summaries = [_summary([r for r in val_rows if r["method"] == method], method)
                 for method in ("calibrated_smooth_margin", "smooth_5pct_margin",
                                "cvar_greedy_q99")]
    _write_csv(run_dir / f"{args.cohort}_raw.csv", val_rows)
    _write_csv(run_dir / f"{args.cohort}_summary.csv", summaries)
    _write_csv(run_dir / f"{args.cohort}_paired_comparisons.csv",
               _paired_comparisons(val_rows))
    config = {
        "evaluation_cohort": args.cohort,
        "evaluation_seeds": list(eval_seeds),
        "calibration_seeds": list(CALIBRATION_SEEDS),
        "selected_margin": margin,
        "margin_grid": MARGIN_GRID.tolist(),
        "selection_rule": "highest mean calibration bits with Wilson 95% upper violation bound <= 0.10; fallback minimizes that bound",
        "selection_interval_caveat": "Wilson bounds across the searched margin grid are a screening heuristic, not simultaneous post-selection confidence bounds",
        "calibration_risk_target": 0.10,
        "cohort_size": 100,
        "tones": args.tones,
        "rho": args.rho,
        "energy_budget": args.tones * args.rho,
        "pilots": args.pilots,
        "bmax": args.bmax,
        "posterior_scenarios": args.scenarios,
        "calibration_noise_color_db": 0.0,
        "calibration_delay_decay": 2.0,
        "validation_noise_color_db": args.validation_noise_color_db,
        "validation_delay_decay": args.validation_delay_decay,
        "cvar_confidence": 0.99,
        "gap_db": 9.8,
        "python": sys.version,
        "numpy": np.__version__,
        "platform": platform.platform(),
        "interpretation": "calibration selection on synthetic model; validation is independent; no deployment guarantee",
    }
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "run_config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    print(f"selected margin={margin:.2f} on {len(CALIBRATION_SEEDS)} calibration seeds")
    for row in summaries:
        print("{method:26s} bits={mean_bits:7.1f} over={over_budget_cases:3d}/{cases} "
              "CI=[{over_budget_wilson95_low:.3f},{over_budget_wilson95_high:.3f}] "
              "mean-over={mean_overspend_pct:.3f}%".format(**row))
    print(f"saved calibration and {args.cohort} artifacts under {run_dir}")


if __name__ == "__main__":
    main()
