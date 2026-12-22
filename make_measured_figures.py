"""Create project-style comparison figures from the measured CSI probe summary."""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from run_measured_csi_probe import load_records, pick_budget
from src.baseline import allocate_scan
from src.modified import allocate_heap
from run_robust_experiments import GAP

ROOT = Path(__file__).resolve().parent
SUMMARY = ROOT / "results" / "measured_csi_0c53" / "measured_proxy_summary.csv"
OUT = ROOT / "report" / "assets" / "source_figures"
LABELS = ["Plug-in", "Fixed 5%", "Envelope 16%"]
METHODS = ["plugin", "fixed_5pct", "synthetic_envelope_16pct"]
COLORS = ["#2f75d6", "#ef6533", "#159a77"]


def load_summary():
    with SUMMARY.open(newline="", encoding="utf-8") as stream:
        rows = {row["method"]: row for row in csv.DictReader(stream)}
    return [rows[method] for method in METHODS]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = load_summary()
    violations = [int(row["over_budget_cases"]) for row in rows]
    bits = [float(row["mean_bits"]) for row in rows]
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.5))
    bars = axes[0].bar(LABELS, violations, color=COLORS, width=.62)
    axes[0].set_title("Measured trace: budget violations")
    axes[0].set_ylabel("Over-budget frames (of 290)")
    axes[0].set_ylim(0, 3)
    axes[0].set_yticks([0, 1, 2])
    for bar in bars:
        axes[0].text(bar.get_x() + bar.get_width()/2, .08, "0 / 290",
                     ha="center", va="bottom", fontsize=10, fontweight="bold")
    bars = axes[1].bar(LABELS, bits, color=COLORS, width=.62)
    axes[1].set_title("Bit yield under the same selected budget")
    axes[1].set_ylabel("Mean bits per 1,024-tone frame")
    axes[1].set_ylim(0, max(bits) * 1.18)
    for bar, value in zip(bars, bits):
        axes[1].text(bar.get_x() + bar.get_width()/2, value + 35,
                     f"{value:,.0f}", ha="center", fontsize=10)
    fig.suptitle("DICHASUS 0c53 measured-channel proxy (one static position)", fontsize=13)
    fig.text(.5, .01, "290 held-out snapshots; first 20 formed the estimate. Descriptive only; frames are dependent.",
             ha="center", color="#555555", fontsize=9)
    fig.tight_layout(rect=(0, .05, 1, .93))
    fig.savefig(OUT / "fig6_measured_tradeoff.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    scan = np.array([float(row["median_scan_ms"]) for row in rows])
    heap = np.array([float(row["median_heap_ms"]) for row in rows])
    speed = np.array([float(row["median_speedup"]) for row in rows])
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.5))
    x = np.arange(len(LABELS)); width = .34
    axes[0].bar(x - width/2, scan, width, label="NumPy scan", color="#2f75d6")
    axes[0].bar(x + width/2, heap, width, label="Heap", color="#ef6533")
    axes[0].set_xticks(x, LABELS)
    axes[0].set_yscale("log")
    axes[0].set_ylabel("Median allocation time (ms, log scale)")
    axes[0].set_title("Runtime on measured CSI gains")
    axes[0].legend(frameon=False)
    bars = axes[1].bar(LABELS, speed, color=COLORS, width=.62)
    axes[1].axhline(1, color="#777777", linestyle="--", linewidth=1)
    axes[1].set_ylabel("Scan time / heap time")
    axes[1].set_title("Paired median speed-up")
    axes[1].set_ylim(0, max(speed) * 1.22)
    for bar, value in zip(bars, speed):
        axes[1].text(bar.get_x() + bar.get_width()/2, value + .2,
                     f"{value:.2f}×", ha="center", fontsize=10)
    fig.suptitle("Measured-channel probe: allocator performance", fontsize=13)
    fig.text(.5, .01, "Same measured gain estimate and budget per policy; timing is local to this run.",
             ha="center", color="#555555", fontsize=9)
    fig.tight_layout(rect=(0, .05, 1, .93))
    fig.savefig(OUT / "fig7_measured_runtime.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    csi, snr_db = load_records()
    train_h = csi[:20, 0, :]
    h_est = train_h.mean(axis=0)
    noise = float(np.median(np.mean(np.abs(train_h) ** 2, axis=1) /
                            np.power(10.0, snr_db[:20, 0] / 10.0)))
    gain = np.maximum(np.abs(h_est) ** 2 - noise / 20, 1e-12) / noise
    budget = pick_budget(gain)
    measured_h = csi[-1, 0, :]
    measured_gain = np.maximum(np.abs(measured_h) ** 2 / noise, 1e-12)
    allocation = allocate_scan(gain, budget, GAP, 15).bits
    fig, axes = plt.subplots(2, 1, figsize=(10, 5.2), sharex=True)
    axes[0].plot(np.arange(len(gain)), 10 * np.log10(gain), color="#222222", lw=1.5)
    axes[0].set_ylabel("estimated gain (dB)")
    axes[0].set_title("DICHASUS 0c53: measured channel profile and example loading")
    axes[1].bar(np.arange(len(gain)), allocation, color="#2f75d6", width=.85)
    axes[1].set_ylabel("bits per tone")
    axes[1].set_xlabel("subcarrier index (antenna 0)")
    fig.text(.5, .01, "Estimate: first 20 CSI snapshots; display frame: final snapshot. Proxy model only.",
             ha="center", color="#555555", fontsize=9)
    fig.tight_layout(rect=(0, .04, 1, .95))
    fig.savefig(OUT / "fig8_measured_example.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    sizes = [64, 256, 1024]
    scan_cost, heap_cost = [], []
    for size in sizes:
        g = gain[:size]
        emax = budget * size / len(gain)
        scan_times, heap_times = [], []
        for _ in range(7):
            start = __import__("time").perf_counter(); allocate_scan(g, emax, GAP, 15)
            scan_times.append(__import__("time").perf_counter() - start)
            start = __import__("time").perf_counter(); allocate_heap(g, emax, GAP, 15)
            heap_times.append(__import__("time").perf_counter() - start)
        scan_cost.append(float(np.median(scan_times)) * 1000)
        heap_cost.append(float(np.median(heap_times)) * 1000)
    fig, axis = plt.subplots(figsize=(7.5, 4.5))
    axis.plot(sizes, scan_cost, marker="o", color="#2f75d6", label="NumPy scan")
    axis.plot(sizes, heap_cost, marker="s", color="#ef6533", linestyle="--", label="Heap")
    axis.set_xscale("log", base=2); axis.set_yscale("log")
    axis.set_xticks(sizes, [str(n) for n in sizes])
    axis.set_xlabel("tones from measured CSI trace")
    axis.set_ylabel("median allocation time (ms)")
    axis.set_title("Measured-trace scaling probe (7 timing repeats)")
    axis.legend(frameon=False)
    axis.text(.02, .03, "One channel estimate; local timing, not a population benchmark.",
              transform=axis.transAxes, fontsize=8, color="#555555")
    fig.tight_layout()
    fig.savefig(OUT / "fig9_measured_scaling.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    rho_values = np.array([.01, .03, .1, 1, 10, 40])
    speedups, bit_counts = [], []
    for rho in rho_values:
        emax = budget * (rho / 10.0)
        scan_times, heap_times = [], []
        for _ in range(5):
            start = __import__("time").perf_counter(); scan_result = allocate_scan(gain, emax, GAP, 15)
            scan_times.append(__import__("time").perf_counter() - start)
            start = __import__("time").perf_counter(); allocate_heap(gain, emax, GAP, 15)
            heap_times.append(__import__("time").perf_counter() - start)
        speedups.append(float(np.median(scan_times) / np.median(heap_times)))
        bit_counts.append(int(scan_result.bits.sum()))
    fig, axis = plt.subplots(figsize=(7.5, 4.5))
    axis.plot(rho_values, speedups, color="#ef6533", marker="s", lw=2)
    axis.axhline(1, color="#777777", linestyle="--", linewidth=1)
    axis.set_xscale("log"); axis.set_yscale("log")
    axis.set_xlabel("relative energy per tone (ρ)")
    axis.set_ylabel("scan / heap speed-up")
    axis.set_title("Measured-trace budget sweep (one CSI estimate)")
    for x, y, b in zip(rho_values, speedups, bit_counts):
        axis.annotate(f"B={b}", (x, y), xytext=(3, 5), textcoords="offset points", fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "fig10_measured_budget.png", dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"saved {OUT / 'fig6_measured_tradeoff.png'}")
    print(f"saved {OUT / 'fig7_measured_runtime.png'}")
    for name in ("fig8_measured_example.png", "fig9_measured_scaling.png", "fig10_measured_budget.png"):
        print(f"saved {OUT / name}")


if __name__ == "__main__":
    main()
