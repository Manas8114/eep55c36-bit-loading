"""Conformal-risk-control calibration of a bit-loading planning margin.

Calibration uses fresh seeds 7000--7099. Optional validation uses 7100--7199;
the confirmatory synthetic test uses 8000--8999. The 5000--5999 cohort is
reserved for the earlier, non-CRC heuristic and is not reused here.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

from run_margin_calibration import (
    _case, _evaluate_margin, _paired_comparisons, _summary, _write_csv,
)
from src.metrics import allocation_energy
from src.robust import allocate_cvar_greedy
from run_robust_experiments import GAP


ROOT = Path(__file__).resolve().parent
CALIBRATION_SEEDS = range(7000, 7100)
VALIDATION_SEEDS = range(7100, 7200)
TEST_SEEDS = range(8000, 9000)
MARGIN_GRID = np.round(np.arange(0.0, 1.0001, 0.02), 2)


def calibrate_crc(tones, rho, pilots, bmax, alpha):
    n = len(CALIBRATION_SEEDS)
    raw = []
    candidates = []
    for seed in CALIBRATION_SEEDS:
        case, budget, _ = _case(seed, tones, rho, pilots, bmax, scenarios=2)
        for margin in MARGIN_GRID:
            raw.append(_evaluate_margin(case, budget, margin, bmax))
    for margin in MARGIN_GRID:
        rows = [r for r in raw if r["margin"] == float(margin)]
        violations = sum(int(r["over_budget"]) for r in rows)
        empirical_risk = violations / n
        # Conformal risk control for a [0, 1] monotone loss. For binary
        # violation loss, its finite-sample correction is 1/(n+1).
        crc_upper = (n * empirical_risk + 1.0) / (n + 1.0)
        summary = _summary(rows, f"margin_{margin:.2f}")
        summary.update({
            "margin": float(margin),
            "calibration_empirical_risk": empirical_risk,
            "crc_risk_bound": crc_upper,
            "crc_feasible": int(crc_upper <= alpha),
        })
        candidates.append(summary)
    feasible = [row for row in candidates if row["crc_feasible"]]
    if not feasible:
        raise RuntimeError("CRC margin grid has no feasible candidate; verify the zero-load endpoint")
    # Monotone violation loss: the smallest qualifying margin maximizes bits.
    selected = min(feasible, key=lambda row: row["margin"])
    return float(selected["margin"]), candidates, raw, selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", choices=("validation", "test"), default="validation")
    parser.add_argument("--alpha", type=float, default=0.10,
                        help="target marginal expected per-frame violation loss")
    parser.add_argument("--tones", type=int, default=64)
    parser.add_argument("--rho", type=float, default=10.0)
    parser.add_argument("--pilots", type=int, default=20)
    parser.add_argument("--bmax", type=int, default=15)
    parser.add_argument("--scenarios", type=int, default=128)
    parser.add_argument("--validation-noise-color-db", type=float, default=0.0)
    parser.add_argument("--validation-delay-decay", type=float, default=2.0)
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "crc_margin_calibration")
    args = parser.parse_args()
    if (not 0.0 < args.alpha < 1.0 or args.tones <= 0 or args.rho <= 0 or
            args.pilots <= 0 or args.bmax <= 0 or args.scenarios < 2 or
            not np.isfinite(args.validation_noise_color_db) or
            args.validation_noise_color_db < 0 or
            not np.isfinite(args.validation_delay_decay) or
            args.validation_delay_decay <= 0):
        parser.error("alpha must be in (0,1); dimensions positive; noise color nonnegative; decay positive")

    run_dir = args.out / (f"N{args.tones}_b{args.bmax}_rho{args.rho:g}_p{args.pilots}"
                          f"_alpha{args.alpha:g}_noise{args.validation_noise_color_db:g}"
                          f"_decay{args.validation_delay_decay:g}")
    if args.cohort == "test" and (run_dir / "test_summary.csv").exists():
        parser.error(f"CRC test already evaluated at {run_dir}; use a separate --out only for an explicitly documented rerun")

    margin, candidates, cal_raw, selected = calibrate_crc(
        args.tones, args.rho, args.pilots, args.bmax, args.alpha)
    seeds = VALIDATION_SEEDS if args.cohort == "validation" else TEST_SEEDS
    _write_csv(run_dir / "calibration_candidates.csv", candidates)
    _write_csv(run_dir / "calibration_raw.csv", cal_raw)

    rows = []
    for seed in seeds:
        case, budget, scenarios = _case(
            seed, args.tones, args.rho, args.pilots, args.bmax, args.scenarios,
            args.validation_noise_color_db, args.validation_delay_decay)
        for method, policy_margin in (("crc_smooth_margin", margin),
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

    methods = ("crc_smooth_margin", "smooth_5pct_margin", "cvar_greedy_q99")
    summaries = [_summary([r for r in rows if r["method"] == method], method)
                 for method in methods]
    _write_csv(run_dir / f"{args.cohort}_raw.csv", rows)
    _write_csv(run_dir / f"{args.cohort}_summary.csv", summaries)
    _write_csv(run_dir / f"{args.cohort}_paired_comparisons.csv",
               _paired_comparisons(rows))
    config = {
        "method": "conformal risk control for monotone binary per-frame violation loss",
        "alpha": args.alpha,
        "selected_margin": margin,
        "selected_calibration_empirical_risk": selected["calibration_empirical_risk"],
        "crc_bound": selected["crc_risk_bound"],
        "calibration_seeds": list(CALIBRATION_SEEDS),
        "evaluation_cohort": args.cohort,
        "evaluation_seeds": list(seeds),
        "margin_grid": MARGIN_GRID.tolist(),
        "calibration_noise_color_db": 0.0,
        "calibration_delay_decay": 2.0,
        "validation_noise_color_db": args.validation_noise_color_db,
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
        "guarantee_scope": "marginal expected violation over exchangeable calibration and next synthetic frame; not conditional-on-this-calibration and not robust to distribution shift",
        "source_script": "run_crc_margin_calibration.py",
    }
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "run_config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    print(f"CRC selected margin={margin:.2f}; calibration empirical risk="
          f"{selected['calibration_empirical_risk']:.3f}; bound={selected['crc_risk_bound']:.3f}")
    for summary in summaries:
        print("{method:24s} bits={mean_bits:7.1f} over={over_budget_cases:4d}/{cases:<4d} "
              "CI=[{over_budget_wilson95_low:.3f},{over_budget_wilson95_high:.3f}] "
              "mean-over={mean_overspend_pct:.3f}%".format(**summary))
    print(f"saved CRC calibration and {args.cohort} results under {run_dir}")


if __name__ == "__main__":
    main()
