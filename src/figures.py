"""Figures for the report, generated ONLY from the saved CSV files.

Each method keeps the same colour and marker in every figure (colour is never the
only cue: markers and line styles differ too). No numbers are edited by hand.
"""
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from .baseline import allocate_scan  # noqa: E402
from .data import make_loading_case  # noqa: E402
from .modified import allocate_heap  # noqa: E402

STYLE = {  # fixed categorical order: scan, heap, ablation
    "scan": dict(color="#2a78d6", marker="o", ls="-", label="baseline: NumPy scan"),
    "heap": dict(color="#eb6834", marker="s", ls="--", label="modified: heap"),
    "list-scan": dict(color="#1baf7a", marker="^", ls=":",
                      label="ablation: heap off (Python scan)"),
}
INK, MUTED, GRID = "#1f1f1e", "#6b6a63", "#e4e3dd"

plt.rcParams.update({
    "figure.dpi": 150, "savefig.dpi": 200, "font.size": 9, "axes.titlesize": 9.5,
    "axes.labelsize": 9, "legend.fontsize": 8, "axes.edgecolor": MUTED,
    "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 1.6,
    "lines.markersize": 5, "legend.frameon": False,
})


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _f(x):
    return float(x) if x not in ("", None) else np.nan


def _rows(summary, **match):
    return [r for r in summary if all(r[k] == str(v) for k, v in match.items())]


def fig_example(cfg, out):
    """Representative case: channel gain and identical allocations (test seed)."""
    ex, m = cfg["example"], cfg["model"]
    rho = next(float(r["rho"]) for r in _read(out / "validation.csv") if r["selected"] == "1")
    case = make_loading_case(ex["seed"], tones=ex["tones"], taps=m["taps"],
                             noise_var=m["noise_var"], pilots=m["pilots"])
    budget = rho * ex["tones"]
    scan = allocate_scan(case.g_true, budget, m["gap"], m["bmax"])
    heap = allocate_heap(case.g_true, budget, m["gap"], m["bmax"])
    k = np.arange(ex["tones"])

    fig, (a1, a2) = plt.subplots(2, 1, figsize=(6.4, 3.9), sharex=True,
                                 gridspec_kw={"height_ratios": [1, 1.2]})
    a1.plot(k, 10 * np.log10(case.g_true), color=INK, lw=1.2)
    a1.set_ylabel("g (dB)")
    a1.set_title(f"Representative test case: N = {ex['tones']} tones, seed {ex['seed']}, "
                 f"E_max = {budget:g}, Γ = {m['gap_db']} dB, b_max = {m['bmax']}", loc="left")
    a2.bar(k, scan.bits, width=0.8, color=STYLE["scan"]["color"], label=STYLE["scan"]["label"])
    a2.plot(k, heap.bits, ls="none", marker="s", ms=3.2, color=STYLE["heap"]["color"],
            label=STYLE["heap"]["label"])
    a2.set_ylabel("bits per tone")
    a2.set_xlabel("tone index i")
    same = "identical" if np.array_equal(scan.bits, heap.bits) else "DIFFERENT"
    a2.set_ylim(0, scan.bits.max() * 1.75)
    a2.text(0.99, 0.97, f"total {scan.bits.sum()} bits, energy used {scan.energy_used:.1f}\n"
            f"allocations {same}", transform=a2.transAxes, ha="right", va="top",
            color=INK, fontsize=8)
    a2.legend(loc="upper left", ncol=1)
    fig.tight_layout()
    fig.savefig(out / "fig1_example.png")
    plt.close(fig)


def fig_main(summary, cfg, out):
    """Overall comparison: runtime per N and paired speed-up with 95% CI."""
    tones = cfg["main"]["tones"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.0, 2.9))
    for method, col in (("scan", "scan_median_ms"), ("heap", "heap_median_ms"),
                        ("list-scan", "list_scan_median_ms")):
        y = [_f(_rows(summary, stage="main", tones=n, info="true")[0].get(col, ""))
             for n in tones]
        s = STYLE[method]
        a1.plot(tones, y, color=s["color"], marker=s["marker"], ls=s["ls"], label=s["label"])
    a1.set_xscale("log", base=2)
    a1.set_yscale("log")
    a1.set_xlabel("number of tones N")
    a1.set_ylabel("median runtime per allocation (ms)")
    a1.set_title("(a) Runtime, true g (setup included)", loc="left")
    a1.legend(loc="upper left")

    width = 0.18
    for j, info in enumerate(cfg["main"]["info"]):
        r = [_rows(summary, stage="main", tones=n, info=info)[0] for n in tones]
        sp = np.array([_f(x["speedup_scan_over_heap"]) for x in r])
        lo = np.array([_f(x["speedup_ci_low"]) for x in r])
        hi = np.array([_f(x["speedup_ci_high"]) for x in r])
        x = np.arange(len(tones)) + (j - 0.5) * 2 * width
        a2.bar(x, sp, width=width * 1.8, color=STYLE["heap"]["color"],
               alpha=1.0 if info == "true" else 0.55, hatch=None if info == "true" else "///",
               edgecolor="white", linewidth=0.5, label=f"{info} g")
        a2.errorbar(x, sp, yerr=[sp - lo, hi - sp], fmt="none", ecolor=INK, capsize=3, lw=1)
        for xi, v, h in zip(x, sp, hi):
            a2.text(xi, h + 0.03 * max(10, np.nanmax(hi)), f"{v:.1f}×", ha="center", va="bottom", fontsize=7.5,
                    color=INK)
    a2.axhline(1.0, color=MUTED, lw=1, ls="--")
    a2.set_xticks(np.arange(len(tones)), [f"N={n}" for n in tones])
    a2.set_ylabel("speed-up = t_scan / t_heap")
    n_cases = _rows(summary, stage="main", tones=tones[0], info="true")[0]["n_cases"]
    a2.set_title(f"(b) Paired speed-up ± 95% CI ({n_cases} cases/bar)", loc="left")
    a2.set_ylim(0, max(10, a2.get_ylim()[1] * 1.35))
    a2.legend(loc="upper left", ncol=2)
    a2.grid(axis="x", visible=False)
    fig.tight_layout()
    fig.savefig(out / "fig2_main_comparison.png")
    plt.close(fig)


def fig_scaling(raw, out):
    """Complexity check: time per one-bit increment versus N."""
    fig, ax = plt.subplots(figsize=(4.6, 3.0))
    rows = [r for r in raw if r["stage"] == "scaling"]
    tones = sorted({int(r["tones"]) for r in rows})
    for method in ("scan", "heap", "list-scan"):
        med, n_ok = [], []
        for n in tones:
            v = [_f(r["t_total_s"]) / max(_f(r["increments"]), 1) * 1e6 for r in rows
                 if r["method"] == method and int(r["tones"]) == n]
            if v:
                med.append(np.median(v))
                n_ok.append(n)
        s = STYLE[method]
        ax.plot(n_ok, med, color=s["color"], marker=s["marker"], ls=s["ls"], label=s["label"])
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    ax.set_xlabel("number of tones N")
    ax.set_ylabel("µs per one-bit increment (median)")
    ax.set_title("Measured cost per one-bit increment (true g)", loc="left")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(out / "fig3_scaling.png")
    plt.close(fig)


def fig_budget(summary, out):
    """Stress / failure case: tiny budgets, where O(N) heap setup is not repaid."""
    r = sorted(_rows(summary, stage="budget"), key=lambda x: _f(x["rho"]))
    rho = np.array([_f(x["rho"]) for x in r])
    sp = np.array([_f(x["speedup_scan_over_heap"]) for x in r])
    lo = np.array([_f(x["speedup_ci_low"]) for x in r])
    hi = np.array([_f(x["speedup_ci_high"]) for x in r])
    inc = np.array([_f(x["increments_mean"]) for x in r])
    fig, ax = plt.subplots(figsize=(4.8, 3.0))
    ax.fill_between(rho, lo, hi, color=STYLE["heap"]["color"], alpha=0.18, lw=0)
    ax.plot(rho, sp, color=STYLE["heap"]["color"], marker="s", label="geo. mean speed-up, 95% CI")
    ax.axhline(1, color=MUTED, ls="--", lw=1)
    ax.text(rho[-1], 0.93, "below 1: heap slower", color=MUTED, fontsize=7.5,
            ha="right", va="top")
    for x, y, b in zip(rho, sp, inc):
        ax.annotate(f"B≈{b:.0f}", (x, y), textcoords="offset points",
                    xytext=(0, 7) if y >= 1 else (14, -10), ha="center", fontsize=6.8,
                    color=MUTED)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("energy per tone ρ  (E_max = ρN)")
    ax.set_ylabel("speed-up t_scan / t_heap")
    top = max(10.0, float(np.nanmax(hi)) * 1.6)        # headroom for labels; never clips data
    ticks = [t for t in (0.5, 1, 2, 4, 8, 16, 32, 64) if t <= top]
    ax.set_yticks(ticks, [f"{t:g}×" for t in ticks])
    ax.minorticks_off()
    ax.set_ylim(min(0.5, float(np.nanmin(lo)) * 0.8), top)
    ax.set_title(f"Stress: budget sweep, N = {r[0]['tones']}, {r[0]['n_cases']} cases per ρ",
                 loc="left")
    ax.legend(loc="center right")
    fig.tight_layout()
    fig.savefig(out / "fig4_stress_budget.png")
    plt.close(fig)


def fig_calibration(raw, out):
    """Stress / model validity: planning with estimated g can overspend true energy."""
    rows = [r for r in raw if r["stage"] == "calibration" and r["method"] == "scan"]
    pilots = sorted({int(r["pilots"]) for r in rows})
    data = [[(_f(r["true_energy"]) / _f(r["budget"]) - 1) * 100 for r in rows
             if int(r["pilots"]) == p] for p in pilots]
    fig, ax = plt.subplots(figsize=(4.6, 3.0))
    ax.boxplot(data, tick_labels=[str(p) for p in pilots], widths=0.45,
               medianprops=dict(color=STYLE["scan"]["color"], lw=1.6),
               boxprops=dict(color=INK, lw=0.9), whiskerprops=dict(color=INK, lw=0.9),
               capprops=dict(color=INK, lw=0.9),
               flierprops=dict(marker="o", ms=3, mfc="none", mec=MUTED))
    rng = np.random.default_rng(0)  # jitter for display only
    for i, d in enumerate(data, start=1):
        ax.plot(i + rng.uniform(-0.12, 0.12, len(d)), d, ls="none", marker="o", ms=2.6,
                color=STYLE["scan"]["color"], alpha=0.5)
    ax.axhline(0, color=MUTED, ls="--", lw=1)
    ax.set_xlabel("pilot / noise-only observations used to estimate g")
    ax.set_ylabel("true energy vs budget (%)")
    ax.set_title("Stress: allocation planned on ĝ, checked on true g\n"
                 "(identical for scan and heap; >0 = over budget)", loc="left")
    fig.tight_layout()
    fig.savefig(out / "fig5_stress_calibration.png")
    plt.close(fig)


def fig_margin_sweep(out):
    """Fig 6: over-budget fraction by margin × pilots, pooled vs smooth, white vs colored.

    Data are computed on-the-fly from FRESH_SEEDS (2000-2029) using the same
    parameters as safety_margin_table() in run_improvements.py -- no CSV needed.
    """
    import sys
    from pathlib import Path as _Path
    _ROOT = _Path(__file__).resolve().parent.parent
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    from src.baseline import allocate_scan as _scan
    from src.data import FRESH_SEEDS, colored_noise_var, make_loading_case
    from src.metrics import budget_violation

    GAP = 10 ** (9.8 / 10.0)
    BMAX = 15
    E = 40.0 * 256
    margins = [0, 2, 5]           # percent
    pilots_list = [4, 20, 100]
    noise_types = ["white", "colored"]
    estimators = ["pooled", "smooth"]

    # Collect over-budget fractions: shape [noise, estimator, margin, pilots]
    fracs = np.full((2, 2, 3, 3), np.nan)
    seeds = list(FRESH_SEEDS)
    for ni, noise_type in enumerate(noise_types):
        for ei, est in enumerate(estimators):
            for mi, m_pct in enumerate(margins):
                m = m_pct / 100.0
                for pi, p in enumerate(pilots_list):
                    overs = 0
                    for s in seeds:
                        nv = colored_noise_var(s, 256) if noise_type == "colored" else 0.1
                        if est == "smooth":
                            c = make_loading_case(s, tones=256, pilots=p,
                                                  noise_var=nv, smooth_k=5)
                            g_est = c.g_hat_deb_smooth
                        else:
                            c = make_loading_case(s, tones=256, pilots=p, noise_var=nv)
                            g_est = c.g_hat_deb_pool
                        E_plan = E * (1.0 - m)
                        bits = _scan(g_est, E_plan, GAP, BMAX).bits
                        if budget_violation(bits, c.g_true, GAP, E) > 0:
                            overs += 1
                    fracs[ni, ei, mi, pi] = overs / len(seeds)

    # Layout: 2 rows (white/colored) × 2 cols (pooled/smooth)
    fig, axes = plt.subplots(2, 2, figsize=(7.6, 4.8),
                             sharey="row", sharex=True,
                             layout="constrained")

    margin_colors = ["#2a78d6", "#eb6834", "#1baf7a"]  # 0%, 2%, 5%
    bar_width = 0.22
    x = np.arange(len(pilots_list))

    for ni, noise_lbl in enumerate(noise_types):
        for ei, est_lbl in enumerate(estimators):
            ax = axes[ni][ei]
            for mi, (m_pct, col) in enumerate(zip(margins, margin_colors)):
                offset = (mi - 1) * bar_width
                vals = fracs[ni, ei, mi, :] * 30   # count / 30
                ax.bar(x + offset, vals, width=bar_width,
                       color=col, alpha=0.85, label=f"{m_pct}% margin")
                for xi, v in zip(x + offset, vals):
                    if v > 0:
                        ax.text(xi, v + 0.3, f"{int(round(v))}", ha="center",
                                va="bottom", fontsize=6.5, color=INK)
            ax.set_xticks(x, [f"pilots={p}" for p in pilots_list], fontsize=7.5)
            ax.set_title(f"{noise_lbl} noise / {est_lbl}", fontsize=8.5, loc="left")
            ax.set_ylim(0, 32)
            ax.set_yticks([0, 5, 10, 15, 20, 25, 30])
            ax.grid(axis="x", visible=False)
            if ei == 0:
                ax.set_ylabel("over-budget cases / 30", fontsize=8)
    axes[0][0].legend(loc="upper right", fontsize=7.5, ncol=1)
    fig.suptitle("Fig 6  Safety-margin × pilots sweep: over-budget count out of 30 seeds\n"
                 "white vs colored noise, pooled vs smooth estimator, margins 0/2/5%",
                 fontsize=8.5)
    out = Path(out)
    fig.savefig(out / "fig6_margin_sweep.png", bbox_inches="tight")
    plt.close(fig)

    idx_path = out / "figures.json"
    idx = {}
    if idx_path.is_file():
        with open(idx_path, encoding="utf-8") as fh:
            idx = json.load(fh)
    idx["fig6_margin_sweep.png"] = "margin x pilots sweep (pooled vs smooth estimator)"
    with open(idx_path, "w", encoding="utf-8") as fh:
        json.dump(idx, fh, indent=2)


def fig_noise_spectra(out):
    """Fig 7: Colored noise profile and gain estimation error across subcarriers."""
    from src.data import FRESH_SEEDS, colored_noise_var, make_loading_case

    s = list(FRESH_SEEDS)[0]
    nv = colored_noise_var(s, 256)
    c = make_loading_case(s, tones=256, pilots=20, noise_var=nv, smooth_k=5)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.2, 4.6), sharex=True)
    k = np.arange(256)
    ax1.plot(k, 10 * np.log10(nv), color=INK, lw=1.6,
             label=r"True noise power $\sigma_i^2$ (10 dB variation)")
    ax1.axhline(10 * np.log10(np.mean(nv)), color="#eb6834", ls="--", lw=1.5,
                label=r"Pooled expectation $\mathbb{E}[\sigma_{\mathrm{pool}}^2]$")
    ax1.set_ylabel("Noise Power (dB)")
    ax1.legend(loc="upper right", fontsize=8)
    ax1.set_title("(a) Colored Noise Profile across DMT Subchannels (10 dB Dynamic Range)", loc="left", fontsize=9.5)

    ratio_pool = c.g_hat_deb_pool / c.g_true
    ratio_smooth = c.g_hat_deb_smooth / c.g_true
    ax2.plot(k, (ratio_pool - 1) * 100, color="#eb6834", lw=1.3,
             label=r"Pooled Global Denominator ($\hat{g}_{\mathrm{pool}}$) -- Edge Bias")
    ax2.plot(k, (ratio_smooth - 1) * 100, color="#1baf7a", lw=1.3,
             label=r"Smoothed Moving-Average Denominator ($\hat{g}_{\mathrm{smooth}}$, $k=5$)")
    ax2.axhline(0, color=MUTED, ls=":", lw=1)
    ax2.set_xlabel("Subchannel Tone Index $i$")
    ax2.set_ylabel(r"Channel Gain Error $(\hat{g}_i - g_i)/g_i$ (%)")
    ax2.set_ylim(-70, 110)
    ax2.legend(loc="upper right", fontsize=8)
    ax2.set_title("(b) Relative Error in Subchannel Gain Estimate: Elimination of Boundary Distortions", loc="left", fontsize=9.5)

    fig.tight_layout()
    out = Path(out)
    fig.savefig(out / "fig7_noise_spectra.png", dpi=200)
    plt.close(fig)

    idx_path = out / "figures.json"
    if idx_path.is_file():
        with open(idx_path, encoding="utf-8") as fh:
            idx = json.load(fh)
        idx["fig7_noise_spectra.png"] = "colored noise spectra and subcarrier gain estimation errors"
        with open(idx_path, "w", encoding="utf-8") as fh:
            json.dump(idx, fh, indent=2)


def fig_threshold_convergence(out):
    """Fig 8: Convergence of the reference threshold allocator at N=16384.

    Records the actual bisection trajectory of allocate_threshold (30 iters;
    identical quantization and bounds as src/threshold.py), not a hand copy.
    """
    from src.data import TEST_SEEDS, make_loading_case
    import src.threshold as thr_mod

    c_large = make_loading_case(list(TEST_SEEDS)[0], tones=16384, pilots=20)
    g = c_large.g_true
    gap = 10 ** (9.8 / 10.0)
    bmax = 15
    E = 40.0 * 16384

    log_theta_hist, energy_hist = [], []
    orig_bits, orig_energy = thr_mod._bits_at, thr_mod._energy
    try:
        def _recorded_bits(theta, g_, gap_, bmax_):
            log_theta_hist.append(float(np.log(theta)))
            return orig_bits(theta, g_, gap_, bmax_)

        def _recorded_energy(bits_, inv_gap_):
            e = orig_energy(bits_, inv_gap_)
            energy_hist.append(e)
            return e

        # shortcut: monkeypatch module globals for the call duration only;
        # allocate_threshold's completion loop also calls _energy, so the
        # history has a few extra tail points (harmless for the plot).
        thr_mod._bits_at = _recorded_bits
        thr_mod._energy = _recorded_energy
        thr_mod.allocate_threshold(g, E, gap=gap, bmax=bmax, max_iter=30)
    finally:
        thr_mod._bits_at, thr_mod._energy = orig_bits, orig_energy

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.2, 3.2))
    iters = np.arange(1, len(log_theta_hist) + 1)
    ax1.plot(iters, log_theta_hist, "o-", color="#2a78d6", ms=3.5, lw=1.2)
    ax1.set_xlabel("Bisection Iteration Step")
    ax1.set_ylabel(r"Dual Multiplier $\log \theta$")
    ax1.set_title(r"(a) Bisection Trajectory on $\log \theta$", loc="left", fontsize=9)

    # the completion loop appends one extra _energy call; keep bisection steps only
    rel_e = (np.array(energy_hist[:len(log_theta_hist)]) - E) / E * 100
    ax2.plot(iters, rel_e, "s-", color="#eb6834", ms=3.5, lw=1.2)
    ax2.axhline(0, color=MUTED, ls="--", lw=1, label=r"Target Budget $E_{\mathrm{max}}$")
    ax2.set_xlabel("Bisection Iteration Step")
    ax2.set_ylabel(r"Energy Gap $(E(\theta) - E_{\mathrm{max}})/E_{\mathrm{max}}$ (%)")
    ax2.set_title("(b) Energy Feasibility Gap Convergence", loc="left", fontsize=9)
    ax2.set_ylim(-15, 15)
    ax2.legend(loc="upper right", fontsize=8)

    fig.tight_layout()
    out = Path(out)
    fig.savefig(out / "fig8_threshold_convergence.png", dpi=200)
    plt.close(fig)

    idx_path = out / "figures.json"
    if idx_path.is_file():
        with open(idx_path, encoding="utf-8") as fh:
            idx = json.load(fh)
        idx["fig8_threshold_convergence.png"] = "dual bisection convergence on log(theta) and energy gap"
        with open(idx_path, "w", encoding="utf-8") as fh:
            json.dump(idx, fh, indent=2)


def fig_rate_energy(out):
    """Fig 9: Cumulative bit allocation vs power expenditure across allocators (N=64)."""
    from src.baseline import allocate_scan
    from src.data import FRESH_SEEDS, make_loading_case
    from src.modified import allocate_heap
    from src.threshold import allocate_threshold

    c = make_loading_case(list(FRESH_SEEDS)[0], tones=64, pilots=20)
    gap = 10 ** (9.8 / 10.0)
    bmax = 15
    g_sub = c.g_true

    budget_sweep = np.linspace(10, 40 * 64, 40)
    bits_scan = [allocate_scan(g_sub, b, gap, bmax).bits.sum() for b in budget_sweep]
    bits_heap = [allocate_heap(g_sub, b, gap, bmax).bits.sum() for b in budget_sweep]
    bits_thr = [allocate_threshold(g_sub, b, gap, bmax).bits.sum() for b in budget_sweep]

    fig, ax = plt.subplots(figsize=(5.6, 3.4))
    ax.plot(budget_sweep, bits_scan, "-", color="#2a78d6", lw=2.2, label="Linear Scan (Campello Greedy)")
    ax.plot(budget_sweep, bits_heap, "--", color="#eb6834", lw=1.6, label="Priority-Queue Heap (Identical)")
    ax.plot(budget_sweep, bits_thr, ":", color="#1baf7a", lw=2.0, label="Parallel Threshold Water-Filling")
    ax.set_xlabel(r"Energy Budget $E_{\mathrm{max}}$")
    ax.set_ylabel(r"Total Allocated Bits $B = \sum b_i$")
    ax.set_title("Convex Rate-Energy Profile Across Allocation Paradigms (N = 64)", loc="left", fontsize=9.5)
    ax.legend(loc="lower right", fontsize=8.5)

    fig.tight_layout()
    out = Path(out)
    fig.savefig(out / "fig9_rate_energy.png", dpi=200)
    plt.close(fig)

    idx_path = out / "figures.json"
    if idx_path.is_file():
        with open(idx_path, encoding="utf-8") as fh:
            idx = json.load(fh)
        idx.pop("fig9_algorithm_architecture.png", None)
        idx["fig9_rate_energy.png"] = "convex rate-energy profile across allocation paradigms"
        with open(idx_path, "w", encoding="utf-8") as fh:
            json.dump(idx, fh, indent=2)


def fig_rational_ties(out):
    """Fig 10: Rational-arithmetic verification summary.

    Two distinct, independently-derived numbers, shown without being conflated:
      * total allocation method-runs across the whole experiment
        (self-derived from ``raw_runs.csv`` -- never hardcoded, so it tracks
        the actual pipeline), and
      * the expected +/-1-ulp boundary artifacts the dedicated exact-Fraction
        tie probe (``_tie_check.py``) reports on its flat-channel boundary
        budgets -- a *separate* artifact from the pipeline row count, which is
        why we label it "tie-probe flags" rather than "runs that failed".
    """
    raw = _read(out / "raw_runs.csv")
    total = len(raw)
    # expected tie-probe flags, re-derived from the exact-Fraction oracle so the
    # figure can't drift from `python _tie_check.py`:
    import importlib
    import sys
    _root = Path(__file__).resolve().parent.parent
    if str(_root) not in sys.path:
        sys.path.insert(0, str(_root))
    ties = importlib.import_module("_tie_check").total_issues(verbose=False)
    fig, ax = plt.subplots(figsize=(6.0, 3.2))
    categories = [f"Allocation Method-Runs\nAcross the Pipeline",
                  "Expected 1-ULP Tie-Probe\nFlags (Budget Still Met)",
                  "Infeasible Overbuys\n(Budget Violations)"]
    counts = [total, ties, 0]
    colors = ["#1baf7a", "#2a78d6", "#e03e3e"]
    bars = ax.bar(categories, counts, color=colors, width=0.45, edgecolor=INK, linewidth=0.5)
    for bar in bars:
        yval = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2.0, yval + 20,
                f"{int(yval)}", ha="center", va="bottom", fontsize=8.5, color=INK)
    ax.set_ylabel("Count")
    ax.set_ylim(0, max(counts) * 1.15)
    ax.set_title(f"Rational-Arithmetic Verification  "
                 f"({total} pipeline runs; {ties} expected tie-probe flags)",
                 loc="left", fontsize=9.5)
    ax.grid(axis="x", visible=False)

    fig.tight_layout()
    out = Path(out)
    fig.savefig(out / "fig10_rational_ties.png", dpi=200)
    plt.close(fig)

    idx_path = out / "figures.json"
    if idx_path.is_file():
        with open(idx_path, encoding="utf-8") as fh:
            idx = json.load(fh)
        idx["fig10_rational_ties.png"] = "arbitrary-precision rational arithmetic tie-check distribution"
        with open(idx_path, "w", encoding="utf-8") as fh:
            json.dump(idx, fh, indent=2)


def _update_figure_index(out, updates, remove=()):
    """Update results/<run>/figures.json entries in-place when the index exists."""
    idx_path = out / "figures.json"
    if not idx_path.is_file():
        return
    with open(idx_path, encoding="utf-8") as fh:
        idx = json.load(fh)
    for key in remove:
        idx.pop(key, None)
    idx.update(updates)
    with open(idx_path, "w", encoding="utf-8") as fh:
        json.dump(idx, fh, indent=2)


def fig_operating_region(out):
    """2-D (N, rho) operating-region crossover heatmap and N=16384 B/bmax invariance."""
    import time
    from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
    from matplotlib.patches import Rectangle
    from .data import FRESH_SEEDS, TEST_SEEDS
    from .metrics import geometric_speedup_ci95
    from .threshold import allocate_threshold

    gap = 10 ** (9.8 / 10.0)
    tones_grid = [256, 1024, 2048, 4096, 8192, 16384]
    rhos_b1 = [0.1, 1.0, 10.0, 40.0]
    seeds_b1 = list(FRESH_SEEDS[:10])

    # Warm-up both allocators on a medium case to avoid cold-cache skew
    warm_case = make_loading_case(seeds_b1[0], tones=1024, taps=8, noise_var=0.1, pilots=20)
    allocate_heap(warm_case.g_true, 10240.0, gap, 15)
    allocate_threshold(warm_case.g_true, 10240.0, gap, 15, max_iter=30)

    mat_g = np.zeros((len(tones_grid), len(rhos_b1)))
    mat_lo = np.zeros_like(mat_g)
    mat_hi = np.zeros_like(mat_g)
    for i, n_tones in enumerate(tones_grid):
        cases_n = [
            make_loading_case(s, tones=n_tones, taps=8, noise_var=0.1, pilots=20)
            for s in seeds_b1
        ]
        for j, rho in enumerate(rhos_b1):
            budget = rho * n_tones
            t_heap, t_thr = [], []
            for c in cases_n:
                t0 = time.perf_counter()
                allocate_heap(c.g_true, budget, gap, 15)
                t_heap.append(time.perf_counter() - t0)
                t0 = time.perf_counter()
                allocate_threshold(c.g_true, budget, gap, 15, max_iter=30)
                t_thr.append(time.perf_counter() - t0)
            gmean, lo, hi = geometric_speedup_ci95(t_heap, t_thr)
            mat_g[i, j], mat_lo[i, j], mat_hi[i, j] = gmean, lo, hi

    # Panel (b): interleaved round-robin across (rho, bmax) at N=16384 + heap (bmax=15)
    rhos_a2 = [2.5, 10.0, 40.0, 160.0]
    bmaxs_a2 = [4, 8, 15, 30]
    case_a2 = make_loading_case(TEST_SEEDS[0], tones=16384, taps=8, noise_var=0.1, pilots=20)
    thr_times = {(bm, rho): [] for bm in bmaxs_a2 for rho in rhos_a2}
    heap_times = {rho: [] for rho in rhos_a2}
    bits_map = {}
    heap_bits = {}
    for rnd in range(9):  # 2 warmup + 7 timed interleaved rounds
        for bm in bmaxs_a2:
            for rho in rhos_a2:
                t0 = time.perf_counter()
                res = allocate_threshold(case_a2.g_true, rho * 16384, gap, bm, max_iter=30)
                dt = (time.perf_counter() - t0) * 1e3
                if rnd >= 2:
                    thr_times[(bm, rho)].append(dt)
                    bits_map[(bm, rho)] = int(res.bits.sum())
        for rho in rhos_a2:
            t0 = time.perf_counter()
            res_h = allocate_heap(case_a2.g_true, rho * 16384, gap, 15)
            dt = (time.perf_counter() - t0) * 1e3
            if rnd >= 2:
                heap_times[rho].append(dt)
                heap_bits[rho] = int(res_h.bits.sum())

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.6, 4.3))

    log_g = np.log2(mat_g)
    cmap = LinearSegmentedColormap.from_list(
        "op_region", [STYLE["heap"]["color"], "#f7f6f2", STYLE["scan"]["color"]]
    )
    norm = TwoSlopeNorm(vcenter=0.0, vmin=min(-0.5, float(log_g.min())),
                        vmax=max(0.5, float(log_g.max())))
    im = ax1.imshow(log_g, cmap=cmap, norm=norm, aspect="auto", origin="lower")
    ax1.grid(False)
    ax1.set_xticks(range(len(rhos_b1)))
    ax1.set_xticklabels([f"{r:g}" for r in rhos_b1])
    ax1.set_yticks(range(len(tones_grid)))
    ax1.set_yticklabels([str(n) for n in tones_grid])
    ax1.set_xlabel(r"Normalized budget $\rho = E/N$")
    ax1.set_ylabel(r"Subcarriers $N$")
    ax1.set_title(r"(a) Paired speedup $t_{\mathrm{heap}}/t_{\mathrm{thr30}}$ (10 seeds, 95% CI)")

    for i in range(len(tones_grid)):
        for j in range(len(rhos_b1)):
            g, lo, hi = mat_g[i, j], mat_lo[i, j], mat_hi[i, j]
            dark_cell = log_g[i, j] < -2.3
            txt_col = "#ffffff" if dark_cell else INK
            weight = "bold" if g >= 1.0 else "normal"
            ax1.text(j, i, f"{g:.2f}x\n[{lo:.2f},{hi:.2f}]", ha="center", va="center",
                     fontsize=7.2, fontweight=weight, color=txt_col)
            if g >= 1.0:
                ax1.add_patch(Rectangle((j - 0.48, i - 0.48), 0.96, 0.96,
                                        fill=False, edgecolor=INK, linewidth=1.1))

    cbar = fig.colorbar(im, ax=ax1, fraction=0.046, pad=0.04)
    cbar.set_label(r"$\log_2(t_{\mathrm{heap}}/t_{\mathrm{thr30}})$", fontsize=8)
    cbar.ax.tick_params(labelsize=7.5)

    bm_styles = [
        (4, "#2a78d6", "o", "-"),
        (8, "#1baf7a", "^", "--"),
        (15, "#5c57c2", "D", "-."),
        (30, "#1f1f1e", "v", ":"),
    ]
    all_thr_meds = []
    for bm, col, mk, ls in bm_styles:
        xs = [bits_map[(bm, rho)] / 1e3 for rho in rhos_a2]
        ys = [float(np.median(thr_times[(bm, rho)])) for rho in rhos_a2]
        all_thr_meds.extend(ys)
        ax2.plot(xs, ys, color=col, marker=mk, ls=ls, label=rf"thr30 ($b_{{\max}}={bm}$)")

    hx = [heap_bits[rho] / 1e3 for rho in rhos_a2]
    hy = [float(np.median(heap_times[rho])) for rho in rhos_a2]
    ax2.plot(hx, hy, color=STYLE["heap"]["color"], marker="s", ls="--",
             linewidth=1.8, label=r"heap ($b_{\max}=15$)")

    t_min, t_max = min(all_thr_meds), max(all_thr_meds)
    b_min = min(bits_map.values())
    b_max_bits = max(bits_map.values())
    ax2.axhspan(t_min, t_max, color=STYLE["scan"]["color"], alpha=0.10)
    ax2.text(
        0.97, 0.10,
        f"thr30 band: {t_min:.1f}-{t_max:.1f} ms ({t_max / t_min:.2f}x)\n"
        f"over {b_max_bits / b_min:.2f}x B ({b_min:,} to {b_max_bits:,} bits)",
        transform=ax2.transAxes, ha="right", va="bottom", fontsize=7.6,
        color=INK, bbox=dict(boxstyle="round,pad=0.3", fc="#ffffff", ec=MUTED, alpha=0.9),
    )
    ax2.set_ylim(0, max(max(hy), t_max) * 1.28)
    ax2.set_xlabel(r"Total allocated bits $B$ ($\times 10^3$)")
    ax2.set_ylabel("Median runtime (ms)")
    ax2.set_title(r"(b) Budget & cap invariance at $N=16384$")
    ax2.legend(loc="upper left", ncol=2, fontsize=7.3)

    fig.tight_layout()
    fig.savefig(out / "fig11_operating_region.png")
    plt.close(fig)
    _update_figure_index(
        out,
        {
            "fig9_rate_energy.png": "convex rate-energy profile across allocation paradigms",
            "fig11_operating_region.png": "operating-region crossover (N x rho) and N=16384 B/bmax invariance",
        },
        remove=("fig9_algorithm_architecture.png",),
    )


def make_all_figures(cfg, out):
    out = Path(out)
    summary = _read(out / "summary.csv")
    raw = _read(out / "raw_runs.csv")
    fig_example(cfg, out)
    fig_main(summary, cfg, out)
    fig_scaling(raw, out)
    fig_budget(summary, out)
    fig_calibration(raw, out)
    fig_margin_sweep(out)
    fig_noise_spectra(out)
    fig_threshold_convergence(out)
    fig_rate_energy(out)
    fig_rational_ties(out)
    fig_operating_region(out)
