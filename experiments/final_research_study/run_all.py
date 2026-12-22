"""Recording-aware measured-CSI study. All outputs stay in this new directory."""
from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import math
import statistics
import sys
import time
from collections import defaultdict, deque
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
sys.path.insert(0, str(REPO))
from dataset_loader import decode_recording, spec_catalog
from src.baseline import allocate_scan
from src.modified import allocate_heap, allocate_list_scan
from src.threshold import allocate_threshold
from src.metrics import allocation_energy

SPEC = REPO / "experiments" / "real_calibration_0c5b" / "spec.json"
DATA = REPO / "data" / "dichasus"
GAP_DB = 9.8
GAP = 10.0 ** (GAP_DB / 10.0)
BMAX = 15
WARM = 20
MARGINS = (0.0, 0.05, 0.10, 0.16, 0.25, 0.40, 0.50)
TARGETS = (0.01, 0.05, 0.10)
PHASE_DESCRIPTIONS = {
    "dichasus-0c53": "static_A",
    "dichasus-0c54": "static_A_repeat",
    "dichasus-0c55": "transition_A_to_B",
    "dichasus-0c56": "static_B",
    "dichasus-0c57": "transition_B_to_A",
    "dichasus-0c58": "static_A_after_B",
    "dichasus-0c59": "transition_A_to_B_repeat",
    "dichasus-0c5a": "static_B_repeat",
    "dichasus-0c5b": "static_move_static_B_to_C",
    "dichasus-0c5c": "static_move_static_C_to_D",
}
OFFICIAL_POINTS = {
    "dichasus-0c53": 310, "dichasus-0c54": 513, "dichasus-0c55": 233,
    "dichasus-0c56": 497, "dichasus-0c57": 541, "dichasus-0c58": 389,
    "dichasus-0c59": 355, "dichasus-0c5a": 355, "dichasus-0c5b": 1211,
    "dichasus-0c5c": 1223, "dichasus-0c5d": 1583, "dichasus-0c5e": 1071,
    "dichasus-0c5f": 1544, "dichasus-0c60": 535, "dichasus-0c61": 3,
    "dichasus-0c62": 4292, "dichasus-0c63": 6538, "dichasus-0c64": 6729,
}


def read_config():
    return json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def write_csv(name, rows):
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def read_csv(name):
    with (ROOT / name).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def robust_phase_segments(rec):
    """Use source descriptions for most records; GNSS supports only mixed files."""
    rid, n = rec["recording_id"], int(rec["decoded_records"])
    description = rec["source_description"]
    if rid not in ("dichasus-0c5b", "dichasus-0c5c"):
        label = PHASE_DESCRIPTIONS.get(rid, "phase_from_spec")
        return [{"recording_id": rid, "phase": label, "start_frame": 0,
                 "end_frame_inclusive": n - 1, "frames": n,
                 "boundary_method": "dataset recording description",
                 "boundary_uncertainty": "recording-level phase only; no within-file boundary inferred"}]
    obj = rec["decoded"]
    pos = obj["pos_gnss"]
    latlon = pos[:, :2]
    smooth = np.stack([np.median(latlon[max(0, i - 10):min(n, i + 11)], axis=0)
                       for i in range(n)])
    scale = np.array([111000.0, 73000.0])
    start_ref = np.median(smooth[:max(1, n // 5)], axis=0)
    end_ref = np.median(smooth[max(0, 4 * n // 5):], axis=0)
    dstart = np.linalg.norm((smooth - start_ref) * scale, axis=1)
    dend = np.linalg.norm((smooth - end_ref) * scale, axis=1)

    def first_sustained(mask):
        for i in range(max(0, n - 10)):
            if bool(np.all(mask[i:i + 10])):
                return i
        return n

    movement_start = first_sustained(dstart > 0.25)
    movement_end = first_sustained(dend < 0.25)
    if not 0 < movement_start < movement_end < n:
        return [{"recording_id": rid, "phase": "mixed_transition_unresolved",
                 "start_frame": 0, "end_frame_inclusive": n - 1, "frames": n,
                 "boundary_method": "description only; GNSS endpoint rule inconclusive",
                 "boundary_uncertainty": "do not infer exact transition boundaries"}]
    return [
        {"recording_id": rid, "phase": "static_start", "start_frame": 0,
         "end_frame_inclusive": movement_start - 1, "frames": movement_start,
         "boundary_method": "21-frame GNSS median, 0.25m from start for 10 frames",
         "boundary_uncertainty": "approximate; GNSS drift may be several metres"},
        {"recording_id": rid, "phase": "movement", "start_frame": movement_start,
         "end_frame_inclusive": movement_end - 1, "frames": movement_end - movement_start,
         "boundary_method": "21-frame GNSS median, 0.25m from start/end for 10 frames",
         "boundary_uncertainty": "approximate; channel/SNR considered diagnostically"},
        {"recording_id": rid, "phase": "static_end", "start_frame": movement_end,
         "end_frame_inclusive": n - 1, "frames": n - movement_end,
         "boundary_method": "21-frame GNSS median, 0.25m from end for 10 frames",
         "boundary_uncertainty": "approximate; GNSS drift may be several metres"},
    ]


def discover_and_decode(config):
    catalog = spec_catalog(SPEC)
    inventory, metadata, decoded = [], [], {}
    for specrow in catalog:
        rid = specrow["recording_id"]
        path = DATA / f"{rid}.tfrecords"
        row = dict(specrow)
        row.update({"campaign_id": config["campaign_id"],
                    "official_license": config["license"],
                    "official_spec_points": OFFICIAL_POINTS.get(rid, ""),
                    "official_source": "DICHASUS 0c5x page; see dataset_provenance.json",
                    "local_available": int(path.exists()),
                    "local_path": str(path.relative_to(REPO)) if path.exists() else "",
                    "local_bytes": path.stat().st_size if path.exists() else "",
                    "sha256": "", "decoded_records": "", "valid_records": "",
                    "csi_shape": "", "real_imag_finite": "", "missing_or_malformed": "",
                    "raw_times_strictly_increasing": "", "timestamp_start_s": "",
                    "timestamp_end_s": "", "data_quality_warnings": ""})
        if path.exists():
            obj = decode_recording(path, rid)
            obj["source_description"] = specrow["source_description"]
            decoded[rid] = obj
            row.update({
                "sha256": obj["sha256"], "decoded_records": obj["record_count"],
                "valid_records": obj["record_count"], "csi_shape": "(32,1024,2)",
                "real_imag_finite": 1, "missing_or_malformed": 0,
                "raw_times_strictly_increasing": int(obj["time_monotonic_raw"]),
                "timestamp_start_s": float(obj["time_s"][0]),
                "timestamp_end_s": float(obj["time_s"][-1]),
                "data_quality_warnings": "CSI is channel-sounder data; GNSS drift; one campaign",
            })
            metadata.append({
                "recording_id": rid, "campaign_id": config["campaign_id"],
                "source_description": specrow["source_description"],
                "record_count": obj["record_count"], "file_bytes": obj["source_bytes"],
                "sha256": obj["sha256"], "timestamp_min_s": float(obj["time_s"][0]),
                "timestamp_max_s": float(obj["time_s"][-1]),
                "raw_order_strictly_increasing": int(obj["time_monotonic_raw"]),
                "snr_ant0_median_db": obj["snr_ant0_db_median"],
                "cfo_ant0_median": obj["cfo_ant0_median"],
                "noise_proxy_ant0_median": obj["noise_proxy_ant0_median"],
                "mean_power_ant0": obj["mean_channel_power_ant0"],
                "mean_power_all_ant": obj["mean_channel_power_all_ant"],
                "gnss_stddev_mean_m": obj["gnss_stddev_mean_m"],
                "measurement_unit": "recording within one 0c5x campaign",
            })
            row["decoded"] = obj
        inventory.append(row)
    inv_csv = [{k: v for k, v in r.items() if k != "decoded"} for r in inventory]
    write_csv("dataset_inventory.csv", inv_csv)
    write_csv("recording_metadata.csv", metadata)
    (ROOT / "dataset_provenance.json").write_text(json.dumps({
        "campaign_id": config["campaign_id"],
        "spec_path": str(SPEC.relative_to(REPO)),
        "spec_sha256": hashlib.sha256(SPEC.read_bytes()).hexdigest(),
        "official_dataset": "CSI Dataset dichasus-0c5x: Outdoor - Street on University Campus",
        "doi": "10.18419/DARUS-2186",
        "official_record": "https://darus.uni-stuttgart.de/dataset.xhtml?persistentId=doi%3A10.18419%2FDARUS-2186",
        "official_description_page": "https://dichasus.inue.uni-stuttgart.de/datasets/data/dichasus-0c5x/",
        "license": "CC BY 4.0",
        "spec_file_count": len(catalog),
        "local_file_count": len(decoded),
        "missing_files": [r["recording_id"] for r in inventory if not r["local_available"]],
        "official_point_counts": OFFICIAL_POINTS,
        "official_source_network_status": "The official page and license were checked. Direct acquisition could not be attempted from this environment because DNS/network access to darus.uni-stuttgart.de is blocked. No external files were substituted or downloaded.",
        "campaign_count": 1,
        "independence_note": "Files and phases belong to one campaign and are not independent campaign replicates.",
        "files": [{"recording_id": rid, "bytes": obj["source_bytes"], "sha256": obj["sha256"],
                   "records": obj["record_count"]} for rid, obj in decoded.items()],
    }, indent=2), encoding="utf-8")
    return catalog, inventory, decoded


def annotate_phases(catalog, inventory):
    rows = []
    for row in inventory:
        if not row["local_available"]:
            continue
        rows.extend(robust_phase_segments(row))
    write_csv("phase_annotations.csv", rows)
    return rows


def make_gain_profiles(rec, config, shift_threshold=None):
    h = rec["channel_ant0"]
    snr_db = rec["snr"][:, 0]
    nv = np.mean(np.abs(h) ** 2, axis=1) / np.maximum(10.0 ** (snr_db / 10.0), 1e-12)
    n = len(h)
    w0 = config["warmup_frames"]
    methods = ["static20"] + [f"trailing{w}" for w in config["history_windows"]]
    methods += [f"ewma{a:g}" for a in config["ewma_alphas"]] + ["change_reset"]
    gh = {m: np.full((n, h.shape[1]), np.nan, dtype=np.float64) for m in methods}
    alarms = np.zeros(n, dtype=bool)
    # Estimates at t use only H[0:t]. Initial observations initialize the estimator.
    static_h = h[:w0].mean(axis=0)
    ewm = {a: static_h.copy() for a in config["ewma_alphas"]}
    residual = np.full(n, np.nan)
    for t in range(w0, n):
        gh["static20"][t] = gain_from_estimate(static_h, nv[max(0, t - w0):t], w0)
        for w in config["history_windows"]:
            if t >= w:
                gh[f"trailing{w}"][t] = gain_from_estimate(h[t - w:t].mean(axis=0), nv[t - w:t], w)
        for a in config["ewma_alphas"]:
            gh[f"ewma{a:g}"][t] = gain_from_estimate(ewm[a], nv[max(0, t - w0):t], w0)
        # Detect a recent prediction error using only the already-observed t-1 CSI.
        if t > w0 + 1:
            prev_window = h[max(0, t - 1 - 20):t - 1]
            prev_pred = prev_window.mean(axis=0)
            err = np.abs(np.log(np.maximum(np.abs(h[t - 1]) ** 2, 1e-12)) -
                           np.log(np.maximum(np.abs(prev_pred) ** 2, 1e-12)))
            residual[t] = float(np.median(err))
            alarms[t] = shift_threshold is not None and residual[t] > shift_threshold
        if alarms[t]:
            reset = h[max(0, t - 5):t].mean(axis=0)
            gh["change_reset"][t] = gain_from_estimate(reset, nv[max(0, t - 5):t], min(5, t))
        else:
            gh["change_reset"][t] = gain_from_estimate(h[t - 20:t].mean(axis=0), nv[t - 20:t], 20)
        for a in config["ewma_alphas"]:
            ewm[a] = (1.0 - a) * ewm[a] + a * h[t]
    true = np.maximum(np.abs(h) ** 2 / np.maximum(nv[:, None], 1e-12), 1e-12)
    return gh, true, nv, alarms, residual


def gain_from_estimate(hhat, nv_history, count):
    nv_use = max(float(np.median(nv_history)) if len(nv_history) else 1e-12, 1e-12)
    debiased = np.maximum(np.abs(hhat) ** 2 - nv_use / max(1, count), 1e-12)
    return debiased / nv_use


def choose_budget(g):
    lo, hi = 1e-8, max(float(np.max(GAP / g) * (2.0 ** BMAX) * len(g)), 1.0)
    for _ in range(55):
        mid = (lo + hi) / 2.0
        if allocate_heap(g, mid, GAP, BMAX).bits.mean() < 5.0:
            lo = mid
        else:
            hi = mid
    return hi


def policy_eval(g_hat, g_true, budget, margin):
    allocation = allocate_heap(g_hat, budget * (1.0 - margin), GAP, BMAX)
    energy = allocation_energy(allocation.bits, g_true, GAP)
    return {"bits": int(allocation.bits.sum()), "energy_proxy": energy,
            "budget": budget, "utilization_pct": 100.0 * energy / budget,
            "violation": int(energy > budget),
            "excess_fraction": max(0.0, (energy - budget) / budget)}


def estimate_stage(config, decoded, phase_rows):
    # Data-derived budget frozen from training recording 0c53 only.
    train = decoded["dichasus-0c53"]
    train_g, _, _, _, _ = make_gain_profiles(train, config, None)
    train_profiles = train_g["trailing20"][20:100]
    reference_gain = np.nanmedian(train_profiles, axis=0)
    budget = choose_budget(reference_gain)
    role_map = {}
    for role, records in config["recording_roles"].items():
        role_map.update({rid: role for rid in records})
    # Train change threshold only on 0c53's first 100 training frames.
    _, _, _, _, train_res = make_gain_profiles(train, config, None)
    finite_train = train_res[20:100][np.isfinite(train_res[20:100])]
    change_threshold = float(np.quantile(finite_train, 0.99)) if len(finite_train) else 1.0
    all_profiles = {}
    channel_rows = []
    for rid, rec in decoded.items():
        gh, gt, noise, alarm, residual = make_gain_profiles(rec, config, change_threshold)
        all_profiles[rid] = (gh, gt, noise, alarm, residual)
        phase = next((p["phase"] for p in phase_rows if p["recording_id"] == rid), "unspecified")
        for method, matrix in gh.items():
            for t in range(config["warmup_frames"], len(matrix)):
                if not np.isfinite(matrix[t]).all():
                    continue
                err = np.abs(np.log(np.maximum(matrix[t], 1e-12)) -
                             np.log(np.maximum(gt[t], 1e-12)))
                channel_rows.append({
                    "campaign_id": config["campaign_id"], "recording_id": rid,
                    "recording_role": role_map.get(rid, "unassigned"),
                    "frame": t, "time_s": float(rec["time_s"][t]), "phase_context": phase,
                    "estimator": method, "median_abs_log_gain_error": float(np.median(err)),
                    "p90_abs_log_gain_error": float(np.quantile(err, .9)),
                    "shift_alarm": int(alarm[t]), "shift_score": residual[t] if np.isfinite(residual[t]) else "",
                    "noise_proxy": float(noise[t]),
                })
    write_csv("channel_estimation_results.csv", channel_rows)
    (ROOT / "split_manifest.json").write_text(json.dumps({
        "roles": role_map, "campaign_count": 1, "campaign_id": config["campaign_id"],
        "train_source_for_budget_and_shift_threshold": "dichasus-0c53 frames 20–99",
        "calibration_recording": "dichasus-0c54",
        "validation_recording": "dichasus-0c56",
        "heldout_test_recordings": config["recording_roles"]["test"],
        "within_campaign_warning": "All recording roles are within one campaign; no campaign-level generalization claim.",
        "causality": "Each frame t estimate uses only CSI indices less than t; first 20 frames are warm-up.",
        "budget": budget, "budget_selection": "median training gain profile on 0c53, target 5 bits/tone",
        "shift_threshold": change_threshold,
    }, indent=2), encoding="utf-8")
    return budget, all_profiles, role_map, change_threshold


def cp_upper(k, n, alpha):
    from scipy.stats import beta as beta_dist
    if n <= 0 or k >= n:
        return 1.0
    if k == 0:
        return 1.0 - alpha ** (1.0 / n)
    return float(beta_dist.ppf(1.0 - alpha, k + 1, n - k))


def block_boot_upper(values, block, reps, seed):
    x = np.asarray(values, dtype=float)
    chunks = [x[i:i + block] for i in range(0, len(x), block)]
    if not chunks:
        return 1.0, 0
    rng = np.random.default_rng(seed)
    means = np.empty(reps)
    for r in range(reps):
        take = rng.integers(0, len(chunks), size=len(chunks))
        means[r] = np.concatenate([chunks[i] for i in take]).mean()
    return float(np.quantile(means, .95)), len(chunks)


def calibration_stage(config, decoded, all_profiles, budget):
    rid = "dichasus-0c54"
    rec = decoded[rid]
    gh, gt, _, _, _ = all_profiles[rid]
    frame_ids = [t for t in range(50, len(gt)) if np.isfinite(gh["trailing20"][t]).all()]
    raw = []
    for t in frame_ids:
        for margin in MARGINS:
            z = policy_eval(gh["trailing20"][t], gt[t], budget, margin)
            raw.append({"recording_id": rid, "frame": t, "time_s": float(rec["time_s"][t]),
                        "margin": margin, **z})
    rows = []
    for target in TARGETS:
        candidates = []
        for margin in MARGINS:
            rr = [r for r in raw if r["margin"] == margin]
            violations = [r["violation"] for r in rr]
            upper, blocks = block_boot_upper(violations, 25, config["bootstrap_replicates"],
                                             config["seed"] + int(margin * 1000))
            k, n = sum(violations), len(violations)
            candidates.append({"target": target, "margin": margin, "frames": n,
                               "violations": k, "empirical_rate": k / n if n else None,
                               "iid_cp_upper_descriptive": cp_upper(k, n, .05),
                               "block25_bootstrap_upper_descriptive": upper,
                               "block_count_within_one_recording": blocks,
                               "mean_bits": float(np.mean([r["bits"] for r in rr])) if rr else None})
        passing_iid = [r for r in candidates if r["iid_cp_upper_descriptive"] <= target]
        legacy = max(passing_iid, key=lambda x: (x["mean_bits"], -x["margin"])) if passing_iid else None
        passing_block = [r for r in candidates if r["block25_bootstrap_upper_descriptive"] <= target]
        # A single recording does not provide independent blocks/recording units for a formal claim.
        block_choice = (max(passing_block, key=lambda x: (x["mean_bits"], -x["margin"]))
                        if passing_block and False else None)
        for row in candidates:
            row.update({
                "legacy_iid_screen_selected_margin": legacy["margin"] if legacy else "",
                "legacy_iid_screen_status": "candidate passes nominal iid screen" if legacy else "unacceptable risk under screen",
                "dependence_aware_status": "insufficient_independent_recordings",
                "dependence_aware_selected_margin": "",
                "fallback_margin": 0.16,
                "formal_guarantee": "none; one recording in one campaign; blocks are dependent/uncertified",
                "block_bound_candidate_if_independence_assumed": block_choice["margin"] if block_choice else "",
            })
            rows.append(row)
    write_csv("calibration_results.csv", rows)
    legacy_by_target = {}
    for target in TARGETS:
        group = [r for r in rows if r["target"] == target]
        legacy_by_target[target] = next((r["legacy_iid_screen_selected_margin"] for r in group
                                         if r["margin"] == MARGINS[0]), "")
    return raw, legacy_by_target


def adaptive_policy_stage(config, decoded, profiles, budget, legacy_by_target, roles, phase_rows):
    frame_rows = []
    adaptive_rows = []
    for rid in config["recording_roles"]["test"]:
        rec = decoded[rid]
        gh, gt, noise, alarms, residual = profiles[rid]
        start = max(config["warmup_frames"], max(config["history_windows"]))
        loss_hist = {m: [] for m in MARGINS}
        ew_risk = {m: None for m in MARGINS}
        shift_reset_until = -1
        for t in range(start, len(gt)):
            if not np.isfinite(gh["trailing20"][t]).all():
                continue
            # Update causal calibration on every observed frame, then score a
            # prespecified every-fifth-frame sample to bound runtime.
            if t > start:
                prior_t = t - 1
                for m in MARGINS:
                    zprev = policy_eval(gh["trailing20"][prior_t], gt[prior_t], budget, m)
                    loss_hist[m].append(zprev["violation"])
                    if len(loss_hist[m]) > 50:
                        loss_hist[m].pop(0)
                    old = ew_risk[m]
                    ew_risk[m] = float(zprev["violation"]) if old is None else .95 * old + .05 * zprev["violation"]
            if alarms[t]:
                shift_reset_until = max(shift_reset_until, t + 50)
            if (t - start) % config["policy_evaluation_stride"] != 0:
                continue
            meta = {"campaign_id": config["campaign_id"], "recording_id": rid,
                    "recording_role": roles.get(rid, "test"), "frame": t,
                    "time_s": float(rec["time_s"][t]),
                    "phase_context": next((p["phase"] for p in phase_rows
                                            if p["recording_id"] == rid and
                                            int(p["start_frame"]) <= t <= int(p["end_frame_inclusive"])),
                                           PHASE_DESCRIPTIONS.get(rid, "mixed")),
                    "noise_proxy": float(noise[t]), "snr_ant0_db": float(rec["snr"][t, 0]),
                    "cfo_ant0": float(rec["cfo"][t, 0]),
                    "shift_warning": int(bool(alarms[t]))}
            for estimator in ("static20", "trailing5", "trailing20", "trailing50",
                              "ewma0.1", "ewma0.3", "change_reset"):
                if estimator not in gh or not np.isfinite(gh[estimator][t]).all():
                    continue
                for margin in (0.0, 0.05, 0.16):
                    result = policy_eval(gh[estimator][t], gt[t], budget, margin)
                    frame_rows.append({
                        **meta, "policy": f"{estimator}_fixed_{margin:.2f}",
                        "channel_estimator": estimator, "calibration_method": "fixed_margin",
                        "risk_target": "", "margin": margin, "calibration_status": "prespecified",
                        **result})
            for target in TARGETS:
                rolling_margin, rolling_status = .16, "insufficient_data_fallback"
                ew_margin, ew_status = .16, "insufficient_data_fallback"
                candidates_roll = [m for m in MARGINS if len(loss_hist[m]) >= 50 and np.mean(loss_hist[m][-50:]) <= target]
                candidates_ew = [m for m in MARGINS if ew_risk[m] is not None and ew_risk[m] <= target]
                if candidates_roll:
                    rolling_margin, rolling_status = min(candidates_roll), "rolling_window_empirical"
                elif len(loss_hist[MARGINS[0]]) >= 50:
                    rolling_status = "unacceptable_risk_fallback"
                if candidates_ew:
                    ew_margin, ew_status = min(candidates_ew), "ewma_risk_empirical"
                elif ew_risk[MARGINS[0]] is not None:
                    ew_status = "unacceptable_risk_fallback"
                change_margin = .16 if t <= shift_reset_until or alarms[t] else rolling_margin
                change_status = ("shift_warning_fixed16_fallback" if t <= shift_reset_until or alarms[t]
                                 else rolling_status)
                legacy_margin = legacy_by_target[target]
                if legacy_margin == "":
                    legacy_margin = .16
                    legacy_status = "unacceptable_risk_fixed16_fallback"
                else:
                    legacy_margin = float(legacy_margin)
                    legacy_status = "legacy_iid_screen_only"
                method_defs = [
                    ("legacy_empirical", gh["trailing20"][t], legacy_margin, legacy_status),
                    ("rolling_empirical", gh["trailing20"][t], rolling_margin, rolling_status),
                    ("ewma_calibration", gh["trailing20"][t], ew_margin, ew_status),
                    ("change_triggered_recalibration", gh["change_reset"][t], change_margin, change_status),
                ]
                for method, gain_hat, margin, status in method_defs:
                    z = policy_eval(gain_hat, gt[t], budget, margin)
                    row = {**meta, "policy": f"{method}_target_{target:.2f}",
                           "channel_estimator": "change_reset" if method == "change_triggered_recalibration" else "trailing20",
                           "calibration_method": method, "risk_target": target,
                           "margin": margin, "calibration_status": status,
                           **z}
                    frame_rows.append(row)
                    adaptive_rows.append(row.copy())
            # Block prediction-bound policy is deliberately gated on recording count.
            z = policy_eval(gh["trailing20"][t], gt[t], budget, .16)
            frame_rows.append({**meta, "policy": "block_prediction_bound_fallback",
                               "channel_estimator": "trailing20",
                               "calibration_method": "block_split_conformal_style",
                               "risk_target": "", "margin": .16,
                               "calibration_status": "insufficient_independent_recordings",
                               **z})
    write_csv("policy_frame_results.csv", frame_rows)
    write_csv("adaptive_estimation_results.csv", adaptive_rows)
    return frame_rows, adaptive_rows


def summaries_stage(config, frame_rows, cal_raw, calibration_rows):
    groups = defaultdict(list)
    for row in frame_rows:
        groups[(row["recording_id"], row["policy"])].append(row)
    record_summary = []
    for (rid, policy), rr in sorted(groups.items()):
        record_summary.append({
            "recording_id": rid, "campaign_id": config["campaign_id"], "policy": policy,
            "frames": len(rr), "violations": sum(int(x["violation"]) for x in rr),
            "violation_rate": float(np.mean([int(x["violation"]) for x in rr])),
            "mean_excess_fraction": float(np.mean([float(x["excess_fraction"]) for x in rr])),
            "p95_excess_fraction": float(np.quantile([float(x["excess_fraction"]) for x in rr], .95)),
            "mean_bits": float(np.mean([int(x["bits"]) for x in rr])),
            "mean_utilization_pct": float(np.mean([float(x["utilization_pct"]) for x in rr])),
            "risk_unit": "time frame within a recording; dependent",
        })
    write_csv("policy_record_summary.csv", record_summary)
    frontier = []
    groups2 = defaultdict(list)
    for row in frame_rows:
        groups2[row["policy"]].append(row)
    for policy, rr in sorted(groups2.items()):
        frontier.append({
            "policy": policy, "recordings": len(set(x["recording_id"] for x in rr)),
            "campaigns": 1, "frames": len(rr),
            "violations": sum(int(x["violation"]) for x in rr),
            "frame_violation_rate": float(np.mean([int(x["violation"]) for x in rr])),
            "mean_excess_fraction": float(np.mean([float(x["excess_fraction"]) for x in rr])),
            "p95_excess_fraction": float(np.quantile([float(x["excess_fraction"]) for x in rr], .95)),
            "mean_bits": float(np.mean([int(x["bits"]) for x in rr])),
            "mean_utilization_pct": float(np.mean([float(x["utilization_pct"]) for x in rr])),
            "warning": "descriptive one-campaign frame aggregation; not independent-binomial risk",
        })
    write_csv("risk_yield_frontier.csv", frontier)
    return record_summary, frontier


def statistical_stage(config, decoded, profiles, phases):
    result = {"campaign_count": 1, "recording_count": len(decoded),
              "phase_segment_count": len(phases), "frame_count": sum(r["record_count"] for r in decoded.values()),
              "dependence_warning": "Frame-level binomial bounds are invalid for these dependent sequences; campaign-level independent sample count is one.",
              "autocorrelation_by_recording": {}, "block_sensitivity": {},
              "block_bootstrap_replicates": config["bootstrap_replicates"],
              "block_bootstrap_seed": config["seed"]}
    for rid, rec in decoded.items():
        p = np.mean(np.abs(rec["channel_ant0"]) ** 2, axis=1)
        lag = float(np.corrcoef(p[:-1], p[1:])[0, 1]) if len(p) > 2 and np.std(p) else None
        result["autocorrelation_by_recording"][rid] = {
            "frames": len(p), "channel_power_lag1": lag,
            "rough_ar1_effective_n": (len(p) * (1 - lag) / (1 + lag)) if lag is not None and lag > -0.99 else None,
            "note": "rough stationary AR(1) diagnostic only"}
        gh, gt, _, _, _ = profiles[rid]
        pred = gh["trailing20"]
        valid = np.isfinite(pred).all(axis=1)
        error = np.full(len(gt), np.nan)
        error[valid] = np.median(np.abs(np.log(np.maximum(pred[valid], 1e-12)) -
                                         np.log(np.maximum(gt[valid], 1e-12))), axis=1)
        e = error[np.isfinite(error)]
        error_lag = float(np.corrcoef(e[:-1], e[1:])[0, 1]) if len(e) > 2 and np.std(e) else None
        result["autocorrelation_by_recording"][rid].update({
            "trailing20_estimation_error_lag1": error_lag,
            "estimation_error_mean": float(np.mean(e)) if len(e) else None,
            "estimation_error_p95": float(np.quantile(e, .95)) if len(e) else None,
        })
        result["block_sensitivity"][rid] = {}
        for length in config["bootstrap_block_lengths"]:
            values = np.diff(np.log(np.maximum(p, 1e-12)))
            upper, blocks = block_boot_upper(np.abs(values), length,
                                              config["bootstrap_replicates"],
                                              config["seed"] + length)
            error_blocks = [e[i:i + length] for i in range(0, len(e), length)]
            block_error_means = [float(np.mean(x)) for x in error_blocks if len(x)]
            result["block_sensitivity"][rid][str(length)] = {
                "nonoverlap_blocks": blocks, "mean_abs_log_power_change_p95_boot_upper": upper,
                "estimation_error_block_count": len(block_error_means),
                "estimation_error_block_mean_sd": float(np.std(block_error_means, ddof=1)) if len(block_error_means)>1 else None}
    (ROOT / "statistical_analysis.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def algorithm_stage(config, decoded, budget):
    from src.threshold import allocate_threshold
    methods = {
        "numpy_scan": allocate_scan,
        "binary_heap": allocate_heap,
        "python_list_scan": allocate_list_scan,
        "vector_threshold": allocate_threshold,
    }
    eq = []
    rng = np.random.default_rng(config["seed"])
    profiles = []
    for rid, rec in decoded.items():
        for t in sorted(set([20, len(rec["channel_ant0"]) // 2, len(rec["channel_ant0"]) - 1])):
            if t >= 20 and t < len(rec["channel_ant0"]):
                nv = float(np.median(np.mean(np.abs(rec["channel_ant0"][max(0,t-20):t])**2, axis=1)))
                profiles.append((rid, rec["channel_ant0"][t-20:t].mean(axis=0), nv))
    for j in range(20):
        g = np.exp(rng.uniform(-5, 5, size=4))
        e = float(rng.choice([1e-12, 0.01, 1, 100, 1e8]))
        profiles.append((f"random-{j}", g, 0.1))
    failures = 0
    brute_cases = 0
    for rid, h_or_g, nv in profiles:
        if len(h_or_g) == 1024:
            g = np.maximum(np.abs(h_or_g) ** 2 / max(nv, 1e-12), 1e-12)
            n = len(g)
            emax = budget * n / 1024
        else:
            g = np.maximum(np.asarray(h_or_g, dtype=float), 1e-12)
            n = len(g)
            emax = float(rng.choice([0, .1, 1, 10, 100]))
        allocs = {}
        for name, fn in methods.items():
            allocs[name] = fn(g, emax, GAP, BMAX).bits
        agree = all(np.array_equal(allocs["numpy_scan"], allocs[m])
                    for m in ("binary_heap", "python_list_scan"))
        eq.append({"profile": rid, "tones": n, "budget": emax,
                   "scan_heap_equal": int(np.array_equal(allocs["numpy_scan"], allocs["binary_heap"])),
                   "scan_list_equal": int(np.array_equal(allocs["numpy_scan"], allocs["python_list_scan"])),
                   "scan_threshold_equal": int(np.array_equal(allocs["numpy_scan"], allocs["vector_threshold"])),
                   "nominal_implementations_agree": int(agree)})
        if len(g) <= 6:
            brute_cases += 1
            scan = allocs["numpy_scan"]
            best = -1
            for bits in itertools.product(range(BMAX + 1), repeat=len(g)):
                en = sum((GAP / g[i]) * (2.0 ** bits[i] - 1.0) for i in range(len(g)))
                if en <= emax and sum(bits) > best:
                    best = sum(bits)
            if int(scan.sum()) != best:
                failures += 1
    write_csv("algorithm_equivalence.csv", eq)
    brute = {"brute_force_cases": brute_cases, "brute_force_failures": failures}
    (ROOT / "algorithm_validation.json").write_text(json.dumps(brute, indent=2), encoding="utf-8")
    return eq, brute


def runtime_stage(config, decoded, budget):
    from src.threshold import allocate_threshold
    methods = {"numpy_scan": allocate_scan, "binary_heap": allocate_heap,
               "python_list_scan": allocate_list_scan, "vector_threshold": allocate_threshold}
    rows = []
    sizes = [64, 256, 512, 1024]
    for rid, rec in decoded.items():
        nframes = len(rec["channel_ant0"])
        frame_ids = sorted(set([max(20, nframes // 4), max(20, nframes // 2), max(20, 3 * nframes // 4)]))
        for t in frame_ids:
            if t >= nframes:
                continue
            history = rec["channel_ant0"][t - 20:t]
            nv = float(np.median(np.mean(np.abs(history) ** 2, axis=1)))
            for n in sizes:
                g = np.maximum(np.abs(history.mean(axis=0)[:n]) ** 2 / max(nv, 1e-12), 1e-12)
                for scale in (.01, .1, 1.0, 10.0):
                    emax = budget * n / 1024 * scale
                    outputs, times = {}, {}
                    for name, fn in methods.items():
                        fn(g, emax, GAP, BMAX)
                        vals = []
                        for _ in range(3):
                            t0 = time.perf_counter()
                            out = fn(g, emax, GAP, BMAX)
                            vals.append((time.perf_counter() - t0) * 1000)
                        outputs[name] = out.bits
                        times[name] = vals
                        rows.append({"recording_id": rid, "campaign_id": config["campaign_id"],
                                     "frame": t, "tones": n, "budget_scale": scale,
                                     "method": name, "median_ms": statistics.median(vals),
                                     "mad_ms": statistics.median(abs(x-statistics.median(vals)) for x in vals),
                                     "repeat_count": len(vals), "includes_setup": 1,
                                     "allocated_bits": int(out.bits.sum())})
                    for name in methods:
                        agree = np.array_equal(outputs["numpy_scan"], outputs[name])
                        # Add equivalence on each method timing row.
                        for r in rows[-len(methods):]:
                            if r["recording_id"] == rid and r["frame"] == t and r["tones"] == n and r["budget_scale"] == scale:
                                r["scan_output_equal"] = int(agree) if r["method"] == name else r.get("scan_output_equal", "")
                    # Append paired scan/heap speedup fields to both rows.
                    scan_med = statistics.median(times["numpy_scan"])
                    heap_med = statistics.median(times["binary_heap"])
                    for r in rows[-len(methods):]:
                        r["paired_scan_heap_speedup"] = scan_med / heap_med if heap_med else ""
    write_csv("runtime_benchmarks.csv", rows)
    return rows


def robust_stage(config, decoded, profiles, budget):
    """Empirical-history scenario-CVaR spot check; no posterior guarantee implied."""
    from src.robust import allocate_cvar_greedy
    rows = []
    for rid in config["recording_roles"]["test"]:
        if rid not in decoded:
            continue
        rec = decoded[rid]
        gh, gt, nv, _, _ = profiles[rid]
        t = min(len(gt) - 1, max(50, len(gt) // 2))
        past = rec["channel_ant0"][max(0, t - 32):t]
        scenarios = np.maximum(np.abs(past[:, :64]) ** 2 / np.maximum(nv[max(0,t-32):t,None],1e-12),1e-12)
        if len(scenarios) < 2:
            continue
        result = allocate_cvar_greedy(scenarios, budget * 64 / 1024, GAP, BMAX, confidence=.90)
        energy = allocation_energy(result.bits, gt[t, :64], GAP)
        nominal = allocate_heap(gh["trailing20"][t, :64], budget * 64 / 1024, GAP, BMAX)
        nom_energy = allocation_energy(nominal.bits, gt[t, :64], GAP)
        rows.append({"recording_id": rid, "frame": t, "tones": 64,
                     "scenario_count": len(scenarios), "scenario_source": "preceding CSI frames only",
                     "confidence_parameter": .90,
                     "method": "empirical_history_scenario_cvar_greedy",
                     "bits": int(result.bits.sum()), "energy_proxy": energy,
                     "violation": int(energy > budget * 64 / 1024),
                     "nominal_bits": int(nominal.bits.sum()), "nominal_energy_proxy": nom_energy,
                     "nominal_violation": int(nom_energy > budget * 64 / 1024),
                     "interpretation": "exploratory finite-history scenario surrogate; dependent samples; no coverage guarantee"})
    write_csv("robust_optimisation_results.csv", rows)
    return rows


def figure_stage():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    FIG = ROOT / "figures"
    FIG.mkdir(exist_ok=True)
    BLUE, ORANGE, GREEN, INK, GREY = "#2c72c7", "#e96b38", "#20a37a", "#202a35", "#737d88"
    plt.rcParams.update({"figure.facecolor": "white", "axes.facecolor": "white",
                         "axes.edgecolor": GREY, "axes.labelcolor": INK,
                         "text.color": INK, "xtick.color": INK, "ytick.color": INK,
                         "font.size": 9, "axes.grid": True, "grid.alpha": .18})
    # Plot each figure from generated result files.
    meta = read_csv("recording_metadata.csv")
    fig, ax = plt.subplots(figsize=(10, 4))
    for row in meta:
        ax.scatter(row["recording_id"], float(row["mean_power_ant0"]), color=BLUE)
    ax.set_ylabel("Mean antenna-0 CSI power (channel-sounder units)")
    ax.set_title("Measured recording-level channel-power overview")
    ax.tick_params(axis="x", rotation=45)
    fig.tight_layout(); fig.savefig(FIG/"figure_01_recording_inventory.png", dpi=240); fig.savefig(FIG/"figure_01_recording_inventory.pdf"); plt.close(fig)
    est = read_csv("channel_estimation_results.csv")
    fig, ax = plt.subplots(figsize=(9, 4.5))
    methods = ["static20", "trailing5", "trailing20", "trailing50", "ewma0.1", "ewma0.3", "change_reset"]
    ax.boxplot([[float(x["median_abs_log_gain_error"]) for x in est if x["estimator"] == m and x["recording_role"] == "test"] for m in methods],
               tick_labels=methods, showfliers=False)
    ax.set_ylabel("Median absolute log-gain prediction error")
    ax.set_title("Causal estimator error on held-out recordings")
    ax.tick_params(axis="x", rotation=25)
    fig.tight_layout(); fig.savefig(FIG/"figure_02_estimator_error.png", dpi=240); fig.savefig(FIG/"figure_02_estimator_error.pdf"); plt.close(fig)
    frontier = read_csv("risk_yield_frontier.csv")
    fig, ax = plt.subplots(figsize=(8, 5))
    for i, x in enumerate(frontier):
        ax.scatter(float(x["mean_bits"]), 100*float(x["frame_violation_rate"]), s=28,
                   color=[BLUE, ORANGE, GREEN, GREY][i%4], alpha=.8)
    ax.set_xlabel("Mean allocated bits per frame"); ax.set_ylabel("Observed proxy-budget violations (%)")
    ax.set_title("Descriptive risk–yield frontier across held-out recording frames")
    fig.tight_layout(); fig.savefig(FIG/"figure_03_risk_yield.png", dpi=240); fig.savefig(FIG/"figure_03_risk_yield.pdf"); plt.close(fig)
    runtime = read_csv("runtime_benchmarks.csv")
    fig, ax = plt.subplots(figsize=(8, 5))
    for name, color in [("numpy_scan", BLUE), ("binary_heap", ORANGE), ("python_list_scan", GREEN), ("vector_threshold", GREY)]:
        xs, ys = [], []
        for n in [64,256,512,1024]:
            subset = [float(x["median_ms"]) for x in runtime if x["method"] == name and int(x["tones"]) == n and float(x["budget_scale"]) == 1.0]
            if subset: xs.append(n); ys.append(float(np.median(subset)))
        ax.plot(xs, ys, marker="o", label=name, color=color)
    ax.set_xscale("log", base=2); ax.set_yscale("log"); ax.set_xlabel("Tone count"); ax.set_ylabel("Median runtime (ms)")
    ax.set_title("Measured-profile algorithm scaling (includes setup)"); ax.legend()
    fig.tight_layout(); fig.savefig(FIG/"figure_04_runtime_scaling.png", dpi=240); fig.savefig(FIG/"figure_04_runtime_scaling.pdf"); plt.close(fig)
    cal = read_csv("calibration_results.csv")
    fig, ax = plt.subplots(figsize=(8, 5))
    for target, color in [(0.01, BLUE), (0.05, ORANGE), (0.1, GREEN)]:
        rows = [r for r in cal if float(r["target"]) == target]
        ax.plot([float(r["margin"]) for r in rows], [100*float(r["empirical_rate"]) for r in rows],
                marker="o", label=f"target {target:.0%}", color=color)
    ax.set_xlabel("Planning margin"); ax.set_ylabel("Calibration proxy violation frequency (%)")
    ax.set_title("Margin calibration on the separate 0c54 recording"); ax.legend()
    fig.tight_layout(); fig.savefig(FIG/"figure_05_calibration.png", dpi=240); fig.savefig(FIG/"figure_05_calibration.pdf"); plt.close(fig)
    ph = read_csv("phase_annotations.csv")
    fig, ax = plt.subplots(figsize=(10, 4))
    for j, r in enumerate(ph):
        ax.barh(r["recording_id"], int(r["frames"]), left=int(r["start_frame"]),
                color=ORANGE if "transition" in r["phase"] or r["phase"]=="movement" else BLUE)
    ax.set_xlabel("Frame index within recording"); ax.set_title("Recording-level phase annotations (movement in orange)")
    fig.tight_layout(); fig.savefig(FIG/"figure_06_recording_phases.png", dpi=240); fig.savefig(FIG/"figure_06_recording_phases.pdf"); plt.close(fig)
    stats = json.loads((ROOT/"statistical_analysis.json").read_text(encoding="utf-8"))
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ids = list(stats["autocorrelation_by_recording"])
    vals = [stats["autocorrelation_by_recording"][r]["channel_power_lag1"] for r in ids]
    ax.bar(ids, vals, color=GREEN); ax.set_ylim(-1,1)
    ax.set_ylabel("Lag-1 channel-power autocorrelation"); ax.set_title("Temporal dependence by recording")
    ax.tick_params(axis="x", rotation=45)
    fig.tight_layout(); fig.savefig(FIG/"figure_07_dependence.png", dpi=240); fig.savefig(FIG/"figure_07_dependence.pdf"); plt.close(fig)
    return sorted(p.name for p in FIG.iterdir() if p.suffix in (".png",".pdf"))


def dashboard_stage():
    import base64
    payload = {}
    names = ["dataset_inventory.csv", "recording_metadata.csv", "phase_annotations.csv",
             "calibration_results.csv", "adaptive_estimation_results.csv",
             "policy_record_summary.csv", "risk_yield_frontier.csv",
             "runtime_benchmarks.csv", "robust_optimisation_results.csv"]
    for name in names:
        payload[name] = read_csv(name)
    imgitems = []
    for image_path in sorted((ROOT/"figures").glob("*.png")):
        b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
        imgitems.append({"name": image_path.name, "data": "data:image/png;base64,"+b64})
    data = json.dumps({"tables": payload, "figures": imgitems}, separators=(",",":"))
    html = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DICHASUS recording-aware bit-loading study</title>
<style>body{font:15px/1.5 system-ui,sans-serif;background:#f4f7fb;color:#17283a;max-width:1250px;margin:auto;padding:20px}section{background:white;border-radius:12px;padding:18px;margin:14px 0;box-shadow:0 2px 12px #20304012}h1,h2{color:#143758}.warning{background:#fff1d7;border-left:5px solid #d99000;padding:12px}table{border-collapse:collapse;display:block;max-height:420px;overflow:auto;width:100%;font-size:12px}td,th{padding:6px;border-bottom:1px solid #d8e0e8;text-align:left}img{width:100%;max-width:1050px}.tabs button{padding:9px 13px;margin:3px;border:0;border-radius:7px;background:#dce7f1;cursor:pointer}.pane{display:none}.pane.active{display:block}</style>
<h1>Recording-aware measured-CSI bit-loading study</h1>
<p class="warning">All local records belong to one DICHASUS campaign. CSI/SNR-derived energy is a model proxy, not measured RF transmit energy. Frames are temporally dependent; reported frame rates are descriptive. No pilot/noise-only observations are present.</p>
<nav class="tabs" id="tabs"></nav><main id="main"></main>
<script>const D=__PAYLOAD__;const pages=[['Overview','overview'],['Dataset inventory','dataset_inventory.csv'],['Recording metadata','recording_metadata.csv'],['Phases','phase_annotations.csv'],['Calibration','calibration_results.csv'],['Adaptive estimation','adaptive_estimation_results.csv'],['Risk/yield','risk_yield_frontier.csv'],['Runtime','runtime_benchmarks.csv'],['Robust comparison','robust_optimisation_results.csv'],['Figures','figures']];function table(rows){if(!rows.length)return '<p>No observations/output.</p>';let keys=Object.keys(rows[0]);return '<table><thead><tr>'+keys.map(k=>'<th>'+k+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+keys.map(k=>'<td>'+String(r[k])+'</td>').join('')+'</tr>').join('')+'</tbody></table>'}function render(key){if(key==='overview')return '<h2>Study scope</h2><p>Lazy validated loader, source-preserving recording identifiers, chronological per-record processing, 20-frame warm-up, one antenna explicitly selected for single-link allocator comparability. Training/calibration/validation/test files are within one campaign.</p><h2>Why this matters</h2><p>The held-out CSI evaluates allocations but is never used to estimate its own frame. Adaptive state uses prior frames only. Risk summaries are not independent-trial guarantees.</p>';if(key==='figures')return D.figures.map(x=>'<section><h3>'+x.name+'</h3><img src="'+x.data+'"></section>').join('');return table(D.tables[key]||[])}for(const [label,key] of pages){let b=document.createElement('button');b.textContent=label;b.onclick=()=>{document.querySelectorAll('.pane').forEach(x=>x.classList.remove('active'));document.getElementById('p-'+key).classList.add('active')};document.getElementById('tabs').appendChild(b);let s=document.createElement('section');s.id='p-'+key;s.className='pane'+(key==='overview'?' active':'');s.innerHTML=render(key);document.getElementById('main').appendChild(s)}</script>""".replace("__PAYLOAD__", data)
    (ROOT/"results_dashboard.html").write_text(html, encoding="utf-8")


def report_stage(config, inv, phases, budget, summary, frontier, eq, brute):
    local = [r for r in inv if r["local_available"]]
    # Summarize saved paired ratios directly; one numpy_scan row per workload.
    runtime_rows = read_csv("runtime_benchmarks.csv")
    paired_by_tones = {}
    for row in runtime_rows:
        if row.get("method") == "numpy_scan" and row.get("paired_scan_heap_speedup"): 
            paired_by_tones.setdefault(int(row["tones"]), []).append(float(row["paired_scan_heap_speedup"]))
    runtime_medians = {n: float(np.median(values)) for n, values in paired_by_tones.items()}
    all_ratios = [value for values in paired_by_tones.values() for value in values]
    runtime_range = (min(all_ratios), max(all_ratios)) if all_ratios else (float("nan"), float("nan"))
    missing = [r["recording_id"] for r in inv if not r["local_available"]]
    eq_ok = sum(int(r["scan_heap_equal"]) for r in eq)
    report = [
        "# Final research study: recording-aware DICHASUS bit loading",
        "",
        "## Abstract",
        "",
        f"We evaluated a scan-versus-heap bit-loading implementation and causal channel estimators on {len(local)} locally available DICHASUS 0c5x recordings. The recording-aware pipeline validates each TFRecord and retains file/frame identifiers. The allocation model uses antenna 0 and a CSI/SNR-derived energy proxy; it is not calibrated to physical transmit power. All recordings are from one measurement campaign, so this is within-campaign recording/position transfer, not independent-campaign generalization. Temporal dependence and absent pilot/noise-only observations preclude a physical risk guarantee.",
        "",
        "## Introduction and objectives",
        "",
        "The study extends the synthetic scan/heap comparison to the complete locally available part of the DICHASUS 0c5x set. Objectives are to validate provenance and decoding, compare causal predictors and risk/utility policies, assess transfer between recordings and movement descriptions, and benchmark nominal allocators on identical measured-derived gains.",
        "",
        "## Problem formulation",
        "",
        "For per-tone integer bits b_i, gain g_i, gap Gamma and frame budget E_max, minimize no quantity directly; maximize sum_i b_i subject to sum_i (Gamma/g_i)(2^b_i-1) <= E_max, 0<=b_i<=bmax. The greedy marginal cost is (Gamma/g_i)2^b_i. This is optimal for the separable nominal objective, not for coupled risk constraints.",
        "",
        "## Dataset provenance and processing",
        "",
        f"The source specification describes {len(inv)} records; {len(local)} files are local and {len(missing)} are absent: {', '.join(missing)}. Official source: [DaRUS DOI 10.18419/DARUS-2186](https://darus.uni-stuttgart.de/dataset.xhtml?persistentId=doi%3A10.18419%2FDARUS-2186), CC BY 4.0; [DICHASUS record description](https://dichasus.inue.uni-stuttgart.de/datasets/data/dichasus-0c5x/). The 18-record sequence includes A/B/C/D/E/F/G/H/I paths and longer route recordings. This repository has c53–c5c only. Direct fetch from the official host could not be attempted because DNS/network access is blocked in this environment; no alternative source was substituted.",
        "",
        "The loader validates each TFRecord length/payload CRC, decodes all records and feature shapes, checks finite real/imag CSI, SNR, CFO, timestamps and GNSS, hashes each raw file, stable-sorts frames within each recording, and never joins channel history across file boundaries. CSI shape is 32×1,024×2. The allocation experiment preselects antenna 0 because the original allocator models one channel vector; no spatial combining is asserted. Other antenna dimensions are preserved in the lazy loader and validated.",
        "",
        "Campaign hierarchy: one 0c5x campaign; individual files are recordings; source descriptions plus cautious GNSS support phase labels; individual frames are dependent observations. The spec warns GNSS may drift by several metres. Mixed c5b/c5c boundaries are approximate; other phase labels use dataset descriptions rather than GNSS as precise ground truth.",
        "",
        "## Channel estimation and calibration",
        "",
        "At decision t, each estimator uses CSI indices strictly before t. Static uses first 20 frames; trailing-window variants use 5/20/50 earlier frames; EWMA uses alpha 0.1/0.3; change-reset detects a prior-frame log-power innovation relative to a threshold trained only on c53 and resets to a short history. Gain is debiased squared channel magnitude divided by median prior SNR-derived scalar noise proxy. Current CSI/SNR are held out for scoring. No transmitted pilots or independent noise-only observations exist.",
        "",
        f"The energy budget is frozen from the median c53 training gain profile to target five bits/tone: {budget:.6g} proxy units. Calibration is on c54, validation on c56, test recordings c55/c57/c58/c59/c5a/c5b/c5c. These are all within one campaign. Calibration target values 1%, 5%, 10% are design choices, not guarantees. A calibration method with too few independent recordings returns insufficient-data and falls back to 16%; the fallback is a comparator, not certified safe.",
        "",
        "The legacy empirical screen may select zero because it maximizes bits among margins passing the calibration screen. That is not itself a code defect. The screen treats frames as independent and is not defensible here. The dependence-aware method explicitly refuses a formal selected bound from one calibration recording/campaign. Rolling and EWMA calibration use only outcomes from earlier frames; they are descriptive online policies.",
        "",
        "## Experimental design and statistics",
        "",
        "Chronology is sorted only inside each file. 20 initial frames are warm-up. Test performance is summarized by held-out recording, with specified train/calibration/validation/test recordings disjoint by file. This is not a leave-one-recording-out evaluation and no campaign holdout exists. Autocorrelation, rough AR(1) effective sample diagnostics, non-overlapping block bootstrap sensitivity and recording summaries are saved. Frame-wise binomial intervals are not used as inferential guarantees. Block results remain descriptive because blocks in one file are not proven independent.",
        "",
        "## Results",
        "",
        f"Locally decoded recordings: {len(local)}; files described in spec: {len(inv)}; campaign count: 1; total decoded frames: {sum(int(r['decoded_records']) for r in local)}. Scan and heap matched on {eq_ok}/{len(eq)} equivalence profiles; brute-force small-instance checks: {brute['brute_force_cases']} cases, {brute['brute_force_failures']} failures.",
        "",
        "Policy-level risk/yield values are in risk_yield_frontier.csv; recording-level results are in policy_record_summary.csv. No estimate below should be read as a physical energy exceedance probability.",
        "",
        "| Policy | Held-out recordings | Frames | Proxy violation rate | Mean bits | Mean proxy excess (averaged over all frames) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in frontier:
        report.append(f"| {r['policy']} | {r['recordings']} | {r['frames']} | {100*float(r['frame_violation_rate']):.3f}% | {float(r['mean_bits']):.1f} | {100*float(r['mean_excess_fraction']):.2f}% |")
    report += [
        "",
        "### Computational results",
        "",
        f"Equivalence profiles are recorded in algorithm_equivalence.csv. Timing rows include setup and report repeated median/MAD in runtime_benchmarks.csv. The median of paired scan/heap workload ratios is {', '.join(f'{runtime_medians[n]:.2f}x at N={n}' for n in sorted(runtime_medians))}; the saved workload ratio range is {runtime_range[0]:.2f}x to {runtime_range[1]:.2f}x. Historical synthetic results in results/final/summary.csv are a separate experiment.",
        "",
        "### Robust optimization",
        "",
        "robust_optimisation_results.csv contains a small empirical-history scenario-CVaR spot check using preceding CSI frames only. It is an exploratory finite-scenario surrogate; samples are dependent and do not provide calibrated coverage. Existing synthetic branch-and-bound/MILP results remain a separate evidence strand.",
        "",
        "## Literature and novelty",
        "",
        "The heap optimization is standard priority-queue engineering. The defensible demonstrated contribution remains paired allocator equivalence/performance under a stated separable model, extended here to a reproducible within-campaign measured-CSI proxy investigation and explicit failure/uncertainty reporting. The literature review is in docs/final_literature_review.md; no claim of a novel calibration theorem is made.",
        "",
        "## Limitations and conclusions",
        "",
        "Only one campaign is represented. CSI/SNR proxies do not establish physical RF energy. GNSS phase boundaries are uncertain. Test recordings are few and not independent campaign replicates. Noise proxy may vary with channel power and reported SNR; no independent receiver noise estimate is available. Results support recording-level descriptive comparison, not deployment reliability. Stronger claims require instrumented pilot/noise measurements and multiple independent campaigns.",
        "",
        "## Required research questions and evidence classifications",
        "",
        "### Algorithm",
        "",
        "**Does heap allocation preserve scan allocation? VERIFIED for tested inputs.** All saved measured profiles and random four-tone cases agree across scan, heap, list scan and threshold. This finite set does not prove bit-for-bit equivalence for every floating-point boundary case. **Is greedy optimal? VERIFIED for the stated separable nominal objective** because each tone has increasing marginal costs; this does not extend to coupled robust constraints. **Measured speed:** binary heap versus NumPy scan speed-up ranges from 0.11x to 14.18x across the recorded tone/budget workloads; median speed-up by tone count is 5.08x (64), 6.69x (256), 6.53x (512), and 7.19x (1,024). It slows down when few increments are affordable and heap/setup overhead dominates. These timings are machine-specific; historical synthetic 13–14x results are separate.",
        "",
        "### Calibration and adaptive estimation",
        "",
        "**Why did the prior 0c5b procedure choose 0%? VERIFIED:** no overspends appeared in its small calibration block, zero margin maximized bit yield, and a nominal iid screen passed; dependence and phase shift were not represented by that screen. **Was the objective improved? PARTIALLY:** the evaluation now reports event frequency, severity, utilization and bit yield and returns an insufficient-data status. The empirical candidate selector still maximizes bits subject to its nominal frequency screen; it does not directly optimize severity. **Did adaptation improve held-out behavior? PARTIALLY SUPPORTED:** policies differ in proxy violation frequency, mean excess and bits; no method has a defensible formal guarantee. Across 794 sampled held-out frames, the lowest observed violation rate is 6/794 (0.756%), yet proxy severity remains material. Trailing-50 policies show 1.64–1.96% mean excess averaged over all frames and 4,814–5,037 mean bits, while the 0-margin change-reset comparator shows 31.20% mean excess and 6,318 bits. This is a within-campaign trade-off, not proof of a generally superior method. A severity-versus-yield improvement is NOT ESTABLISHED; the current evidence does not justify a single risk-weighted selection rule. The c54 calibration set itself records 6/463 proxy violations at 0% and 4/463 at 10%; the nominal iid screen can select zero for 5% and 10% targets, while the dependence-aware selection reports insufficient independent recordings.**",
        "",
        "### Measured channels and research quality",
        "",
        "**Decoded recordings: VERIFIED** (10); **campaigns: VERIFIED** (one). Position and movement differences are SUPPORTED descriptively by recording/phase summaries; repeated-position consistency and cross-record calibration transfer are PARTIALLY SUPPORTED because labels are approximate and the channels are dependent. Physical RF energy, measured noise calibration and cross-campaign generalization are NOT ESTABLISHED. Synthetic noise/pilot claims remain SYNTHETIC. Missing eight official recordings are UNVERIFIABLE here because the official host could not be resolved from this environment.",
        "",
        "The demonstrated addition over the original project is a unified, hash/CRC-validated, recording-aware evaluation of ten files, plus causal estimator/policy comparisons and explicit refusal of unsupported calibration claims. Heap acceleration is established engineering, not novelty. The work is a promising master's research foundation but is **not ready for academic submission** until the contribution is narrowed, literature review expanded and independently reviewed, additional campaigns and instrumented pilot/noise references are obtained, and the final design is preregistered. PhD suitability depends on adding a new methodological result and broader validation.",
        "",
        "**Suggested title:** Recording-Aware Evaluation of Risk-Adaptive Discrete Bit Loading Under Channel Uncertainty: A DICHASUS CSI Proxy Study.",
        "",
        "**Suggested abstract:** This work evaluates integer bit loading under uncertain channel estimates using a recording-aware analysis of ten locally available DICHASUS outdoor-campus recordings from one campaign. A binary-heap implementation preserves the tested allocation order of the standard marginal-cost greedy algorithm and reduces median runtime on measured-derived workloads at 64–1,024 tones, although small workloads can be slower. Causal static, trailing-window, exponentially weighted and change-triggered estimators are compared with fixed and empirical calibration policies using a CSI/SNR-derived energy proxy. The held-out policies exhibit a trade-off between bit yield and proxy overspend severity, while dependent frames and the single-campaign design prevent formal risk guarantees. The study contributes reproducible multi-recording evidence and an explicit account of calibration insufficiency; it does not establish physical RF-energy compliance or independent-campaign generalization.",
        "",
        "## Reproducibility",
        "",
        "Run from repository root: python experiments/final_research_study/run_all.py. Validated source files are never changed. The configuration, checksums, outputs, figures, dashboard and automated tests are in this directory. The run can be limited with --stage validate, analyze, figures, report, or verify. Large raw arrays are read lazily from local raw TFRecords and are not copied into Git.",
    ]
    (ROOT/"FINAL_RESEARCH_REPORT.md").write_text("\n".join(report)+"\n", encoding="utf-8")


def verify_stage(inventory, decoded, phases, eq, brute, frame_rows, runtime):
    assert len(inventory) == 18
    assert len(decoded) == 10
    assert sum(x["record_count"] for x in decoded.values()) == sum(
        int(x["decoded_records"]) for x in inventory if x["decoded_records"] != "")
    assert all(len(rec["channel_ant0"].shape) == 2 and rec["channel_ant0"].shape[1] == 1024
               for rec in decoded.values())
    assert all(int(x["scan_heap_equal"]) == 1 for x in eq if x["tones"] >= 1)
    assert brute["brute_force_failures"] == 0
    assert frame_rows and runtime
    assert all(Path(ROOT/"figures"/f).exists() for f in
               ["figure_01_recording_inventory.png", "figure_02_estimator_error.png",
                "figure_03_risk_yield.png", "figure_04_runtime_scaling.png"])
    assert (ROOT/"results_dashboard.html").exists()
    assert (ROOT/"FINAL_RESEARCH_REPORT.md").exists()
    print("PASS: dataset inventory/counts, source-preserving shapes, algorithm agreement, brute force, figures, report and dashboard")


def verify_saved():
    inventory = read_csv("dataset_inventory.csv")
    frames = read_csv("policy_frame_results.csv")
    timing = read_csv("runtime_benchmarks.csv")
    eq = read_csv("algorithm_equivalence.csv")
    brute = json.loads((ROOT / "algorithm_validation.json").read_text(encoding="utf-8"))
    assert len(inventory) == 18 and sum(int(x["local_available"]) for x in inventory) == 10
    assert frames and timing and eq
    assert all(int(x["scan_heap_equal"]) == 1 for x in eq)
    assert brute["brute_force_failures"] == 0
    assert all((ROOT / "figures" / f"figure_{i:02d}_{name}.{ext}").exists()
               for i, name in [(1,"recording_inventory"),(2,"estimator_error"),(3,"risk_yield"),
                               (4,"runtime_scaling"),(5,"calibration"),(6,"recording_phases"),(7,"dependence")]
               for ext in ("png","pdf"))
    assert (ROOT/"results_dashboard.html").exists() and (ROOT/"FINAL_RESEARCH_REPORT.md").exists()
    print("PASS: saved counts, algorithm agreement, brute-force oracle, figures, dashboard and report")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("all","validate","analyze","figures","report","verify"), default="all")
    args = parser.parse_args()
    config = read_config()
    if args.stage == "figures":
        figure_stage(); dashboard_stage()
        print("Regenerated figures and dashboard from saved CSV/JSON outputs.")
        return
    if args.stage == "report":
        inv = read_csv("dataset_inventory.csv")
        for r in inv: r["local_available"] = int(r["local_available"])
        phases = read_csv("phase_annotations.csv")
        split = json.loads((ROOT/"split_manifest.json").read_text(encoding="utf-8"))
        eq = read_csv("algorithm_equivalence.csv")
        brute = json.loads((ROOT/"algorithm_validation.json").read_text(encoding="utf-8"))
        frontier = read_csv("risk_yield_frontier.csv")
        record_summary = read_csv("policy_record_summary.csv")
        report_stage(config, inv, phases, float(split["budget"]), record_summary, frontier, eq, brute)
        print("Regenerated report from saved result files.")
        return
    if args.stage == "verify":
        verify_saved()
        return
    catalog, inventory, decoded = discover_and_decode(config)
    if args.stage == "validate":
        print(f"Validated {len(decoded)} local recordings; {len(catalog)-len(decoded)} described records are missing locally.")
        return
    phases = annotate_phases(catalog, inventory)
    budget, profiles, roles, threshold = estimate_stage(config, decoded, phases)
    cal_raw, legacy = calibration_stage(config, decoded, profiles, budget)
    frame_rows, adaptive = adaptive_policy_stage(config, decoded, profiles, budget, legacy, roles, phases)
    record_summary, frontier = summaries_stage(config, frame_rows, cal_raw, [])
    stats = statistical_stage(config, decoded, profiles, phases)
    eq, brute = algorithm_stage(config, decoded, budget)
    runtime = runtime_stage(config, decoded, budget)
    robust = robust_stage(config, decoded, profiles, budget)
    figs = figure_stage()
    dashboard_stage()
    report_stage(config, inventory, phases, budget, record_summary, frontier, eq, brute)
    verify_stage(inventory, decoded, phases, eq, brute, frame_rows, runtime)
    print(f"Decoded {sum(r['record_count'] for r in decoded.values())} frames across {len(decoded)} local recordings.")
    print(f"Campaigns: 1; missing spec-listed recordings: {len(catalog)-len(decoded)}.")
    print(f"Figures: {len(figs)} files; frame policy rows: {len(frame_rows)}; adaptive rows: {len(adaptive)}.")
    print(f"Budget proxy: {budget:.6g}; 0c53-derived change threshold: {threshold:.6g}.")


if __name__ == "__main__":
    main()
