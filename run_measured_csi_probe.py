"""Measured-channel proxy evaluation on DICHASUS 0c53.

This uses 20 measured CSI snapshots as a channel-estimation window and the
remaining snapshots as evaluation frames. The snapshots are not transmitted
pilots/noise-only observations, so this is a measured-channel transfer probe,
not validation of the original pilot likelihood or a formal risk guarantee.
"""
import csv
import json
import statistics
import time
from pathlib import Path

import numpy as np

from src.baseline import allocate_scan
from src.modified import allocate_heap
from src.metrics import allocation_energy
from src.tfrecord_minimal import iter_tfrecord, parse_tensor
from run_robust_experiments import GAP

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "measured" / "dichasus-0c53" / "dichasus-0c53.tfrecords"
OUT = ROOT / "results" / "measured_csi_0c53"


def load_records():
    csi, snr = [], []
    for record in iter_tfrecord(DATA):
        h = parse_tensor(record["csi"])
        s = parse_tensor(record["snr"])
        if h.shape != (32, 1024, 2) or s.shape != (32,):
            raise ValueError(f"unexpected measured record shapes: {h.shape}, {s.shape}")
        csi.append(h[..., 0] + 1j * h[..., 1])
        snr.append(s)
    return np.asarray(csi), np.asarray(snr)


def pick_budget(g, target_bits=5.0, bmax=15):
    low, high = 1e-10, float(np.max(1.0 / g) * GAP * (2**bmax) * len(g))
    for _ in range(60):
        mid = (low + high) / 2
        if int(allocate_scan(g, mid, GAP, bmax).bits.sum()) / len(g) < target_bits:
            low = mid
        else:
            high = mid
    return high


def main():
    if not DATA.exists():
        raise SystemExit(f"Dataset missing: {DATA}; download the CC BY 4.0 record first")
    csi, snr_db = load_records()
    pilot_count, antenna = 20, 0
    train_h = csi[:pilot_count, antenna, :]
    h_est = train_h.mean(axis=0)
    snr_lin = np.power(10.0, snr_db[:pilot_count, antenna] / 10.0)
    p_signal = np.mean(np.abs(train_h) ** 2, axis=1)
    noise_var = float(np.median(p_signal / snr_lin))
    gain_hat = np.maximum(np.abs(h_est) ** 2 - noise_var / pilot_count, 1e-12) / noise_var
    budget = pick_budget(gain_hat)

    rows = []
    methods = [("plugin", 0.0), ("fixed_5pct", 0.05), ("synthetic_envelope_16pct", 0.16)]
    for frame in range(pilot_count, len(csi)):
        h_true = csi[frame, antenna, :]
        gain_true = np.maximum(np.abs(h_true) ** 2 / noise_var, 1e-12)
        for method, margin in methods:
            start = time.perf_counter()
            scan = allocate_scan(gain_hat, budget * (1.0 - margin), GAP, 15)
            scan_s = time.perf_counter() - start
            start = time.perf_counter()
            heap = allocate_heap(gain_hat, budget * (1.0 - margin), GAP, 15)
            heap_s = time.perf_counter() - start
            energy = allocation_energy(scan.bits, gain_true, GAP)
            rows.append({
                "frame": frame, "method": method, "margin": margin,
                "bits": int(scan.bits.sum()), "true_energy": energy,
                "budget": budget, "over_budget": int(energy > budget),
                "overspend_pct": max(0.0, energy / budget - 1.0) * 100.0,
                "scan_ms": scan_s * 1000, "heap_ms": heap_s * 1000,
                "speedup_scan_over_heap": scan_s / heap_s if heap_s else float("inf"),
                "allocation_agreement": int(np.array_equal(scan.bits, heap.bits)),
            })
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "measured_proxy_raw.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys()); writer.writeheader(); writer.writerows(rows)
    summary = []
    for method, _ in methods:
        subset = [r for r in rows if r["method"] == method]
        risks = sum(r["over_budget"] for r in subset)
        summary.append({
            "method": method, "frames": len(subset), "over_budget_cases": risks,
            "over_budget_rate": risks / len(subset),
            "mean_bits": statistics.mean(r["bits"] for r in subset),
            "mean_overspend_pct": statistics.mean(r["overspend_pct"] for r in subset),
            "max_overspend_pct": max(r["overspend_pct"] for r in subset),
            "allocation_agreement_rate": statistics.mean(r["allocation_agreement"] for r in subset),
            "median_scan_ms": statistics.median(r["scan_ms"] for r in subset),
            "median_heap_ms": statistics.median(r["heap_ms"] for r in subset),
            "median_speedup": statistics.median(r["speedup_scan_over_heap"] for r in subset),
        })
    with (OUT / "measured_proxy_summary.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=summary[0].keys()); writer.writeheader(); writer.writerows(summary)
    config = {
        "dataset": "DICHASUS dichasus-0c53.tfrecords", "license": "CC BY 4.0",
        "record_count": len(csi), "static_transmitter_position": "A",
        "measurement_duration_seconds": 26.4, "antenna_index": antenna,
        "subcarriers": csi.shape[2], "training_snapshots": pilot_count,
        "evaluation_snapshots": len(csi) - pilot_count,
        "noise_variance_proxy": noise_var, "energy_budget": budget,
        "target_bits_per_tone_for_budget_selection": 5.0,
        "limitations": [
            "CSI snapshots are not transmitted pilot and noise-only observations.",
            "20 adjacent snapshots estimate a quasi-static channel; they are temporally dependent.",
            "Per-antenna reported SNR is converted into one scalar noise-variance proxy.",
            "No independent calibration set; the 5% and 16% margins are imported comparators, not measured-data calibrated.",
            "Measured risk is descriptive for this short static-position recording, with no binomial population guarantee."
        ]
    }
    (OUT / "run_config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    print(json.dumps({"config": config, "summary": summary}, indent=2))


if __name__ == "__main__":
    main()
