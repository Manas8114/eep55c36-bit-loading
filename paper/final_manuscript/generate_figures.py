"""Regenerate paper figures from the saved, audited result CSVs."""
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

REPO = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "figures"
FINAL = REPO / "experiments/final_research_study"
plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "figure.facecolor": "white",
                     "axes.facecolor": "white", "savefig.facecolor": "white",
                     "axes.spines.top": False, "axes.spines.right": False})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / f"{name}.png", dpi=300, bbox_inches="tight")
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    inv = pd.read_csv(FINAL / "dataset_inventory.csv")
    inv = inv.sort_values("recording_id")
    fig, ax = plt.subplots(figsize=(8, 3.5))
    colors = ["#2878b5" if int(v) else "#b5bbc2" for v in inv.local_available]
    ax.bar(inv.recording_id.str.replace("dichasus-", "", regex=False),
           inv.official_spec_points, color=colors, edgecolor="white")
    ax.set_ylabel("Frames listed by official record")
    ax.set_xlabel("DICHASUS recording")
    ax.set_title("Complete specification inventory and local availability")
    ax.tick_params(axis="x", rotation=45)
    ax.text(.99, .97, "Blue: decoded locally   Gray: unavailable locally",
            transform=ax.transAxes, ha="right", va="top", fontsize=8)
    save(fig, "fig1_recording_inventory")

    runtime_all = pd.read_csv(FINAL / "runtime_benchmarks.csv")
    # Each paired ratio is repeated on four method rows; retain one scan row per workload.
    runtime = runtime_all[runtime_all.method == "numpy_scan"].copy()
    fig, ax = plt.subplots(figsize=(6.2, 4))
    for tones, group in runtime.groupby("tones"):
        ax.scatter([tones] * len(group), group.paired_scan_heap_speedup,
                   s=16, alpha=.5, label=f"N={tones}")
        med = group.paired_scan_heap_speedup.median()
        ax.scatter([tones], [med], marker="D", s=40, color="black", zorder=5)
        ax.annotate(f"median {med:.2f}x", (tones, med), xytext=(5, 6),
                    textcoords="offset points", fontsize=7)
    ax.axhline(1, color="#555555", linestyle="--", linewidth=1)
    ax.set_xscale("log", base=2)
    ax.set_xticks(sorted(runtime.tones.unique()), labels=[str(x) for x in sorted(runtime.tones.unique())])
    ax.set_yscale("log")
    ax.set_xlabel("Tones in measured-derived profile")
    ax.set_ylabel("NumPy scan / heap median runtime")
    ax.set_title("Measured-derived allocator timings (setup included)")
    ax.grid(True, which="both", alpha=.2)
    save(fig, "fig2_runtime_speedup")

    risk = pd.read_csv(FINAL / "risk_yield_frontier.csv")
    fig, ax = plt.subplots(figsize=(7, 4.4))
    pts = ax.scatter(risk.mean_bits, risk.mean_excess_fraction * 100,
                     c=risk.frame_violation_rate * 100, cmap="viridis",
                     s=35, edgecolor="white", linewidth=.3)
    cb = fig.colorbar(pts, ax=ax)
    cb.set_label("Observed proxy violations (%)")
    ax.set_xlabel("Mean allocated bits per frame")
    ax.set_ylabel("Mean proxy excess over all frames (%)")
    ax.set_title("Descriptive held-out proxy risk–yield comparison")
    ax.grid(True, alpha=.2)
    ax.text(.99, .02, "794 sampled frames; one campaign; dependent frames",
            transform=ax.transAxes, ha="right", va="bottom", fontsize=8)
    save(fig, "fig3_proxy_risk_yield")

    phase = pd.read_csv(REPO / "experiments/real_calibration_0c5b/policy_comparison.csv")
    phase = phase[phase.method.isin(["plugin", "fixed_16pct"])].copy()
    order = ["static_B", "moving_B_to_C", "static_C"]
    labels = ["Static B", "Movement B to C", "Static C"]
    fig, axes = plt.subplots(1, 2, figsize=(8, 3.5))
    for method, color, label in [("plugin", "#2878b5", "Plug-in (0%)"),
                                 ("fixed_16pct", "#e66b38", "Fixed 16%")]:
        subset = phase.set_index(["method", "phase"]).loc[method]
        values = subset.reindex(order)
        axes[0].plot(labels, values.violation_rate * 100, marker="o", color=color, label=label)
        axes[1].plot(labels, values.mean_excess_pct, marker="o", color=color, label=label)
    axes[0].set_ylabel("Observed proxy violations (%)")
    axes[0].set_title("Violation frequency")
    axes[1].set_ylabel("Mean excess over all frames (%)")
    axes[1].set_title("Mean proxy overspend")
    for ax in axes:
        ax.tick_params(axis="x", rotation=22)
        ax.grid(True, alpha=.2)
    axes[0].legend(frameon=False, fontsize=8)
    fig.suptitle("0c5b transfer across the three annotated phases")
    save(fig, "fig4_0c5b_phase_transfer")

    # Export the exact tabular source rows used by the paper.
    inv.to_csv(Path(__file__).resolve().parent / "tables/dataset_inventory.csv", index=False)
    runtime.groupby("tones").paired_scan_heap_speedup.agg(
        median="median", minimum="min", maximum="max", profiles="count").to_csv(
            Path(__file__).resolve().parent / "tables/runtime_summary.csv")
    risk.to_csv(Path(__file__).resolve().parent / "tables/proxy_risk_yield.csv", index=False)
    phase.to_csv(Path(__file__).resolve().parent / "tables/0c5b_phase_policy.csv", index=False)
    print("Wrote four figure pairs and four source tables from saved CSVs.")


if __name__ == "__main__":
    main()
