"""Write dataset and final research reports from this run's saved artifacts."""
import csv,json
from pathlib import Path
R=Path(__file__).resolve().parent
def read(name):
 with (R/name).open(newline='',encoding='utf-8') as f:return list(csv.DictReader(f))
def main():
 d=json.loads((R/'dataset_validation.json').read_text()); seg=read('phase_segmentation.csv'); rows=read('policy_comparison.csv');cal=read('calibration_results.csv');cfg=json.loads((R/'experiment_config.json').read_text());stats=json.loads((R/'statistical_analysis.json').read_text())
 ds=f'''# Dataset validation report: DICHASUS 0c5b

- Source: `{d['source_file']}` ({d['source_bytes']:,} bytes)
- SHA-256: `{d['source_sha256']}`
- Source specification SHA-256: `{d['spec_sha256']}`
- Dataset: {d['dataset_id']}, {d['carrier_hz']/1e9:.3f} GHz carrier, {d['bandwidth_hz']/1e6:.0f} MHz bandwidth.
- Records: {d['record_count']:,}; valid decoded: {d['valid_records']:,}; malformed: {len(d['missing_or_malformed_records'])}; exact duplicate CSI arrays: {d['exact_duplicate_csi_records']}.
- Every length and payload CRC32C verified. CSI shape: 32 x 1,024 x real/imag float32 per record. Per-record keys: CSI, SNR, CFO, GNSS position, GNSS standard deviation, timestamp.
- Timestamps in file order are not monotone; processing stable-sorts by timestamp before chronology-based segmentation. Timestamp span: {d['timestamp_min_s']:.3f}–{d['timestamp_max_s']:.3f} s.
- GNSS warning: coordinates may drift by several metres and are used only as approximate segmentation support, not precise position truth.

## Approximate phase segmentation

 {''.join(f"- {x['phase']}: sorted frames {x['start_sorted_index']}–{x['end_sorted_index_inclusive']} ({x['frames']}), time {float(x['start_time_s']):.3f}–{float(x['end_time_s']):.3f} s.\n" for x in seg)}

Method: 21-frame rolling median GNSS; approximate B/C endpoints from the first/last fifth; 0.25 m sustained displacement for 10 frames. This agrees with the record description (static, move, static) but remains approximate because GNSS is noisy. See `phase_assignments.csv` and Figure 1/7.
'''
 (R/'dataset_validation_report.md').write_text(ds,encoding='utf-8')
 table='| Phase | Policy | Frames | Violations | Rate | Mean excess % | Max excess % | Mean bits | Mean utilisation % |\n|---|---|---:|---:|---:|---:|---:|---:|---:|\n'
 for x in rows:table+=f"| {x['phase']} | {x['method']} | {x['frames']} | {x['violations']} | {100*float(x['violation_rate']):.2f}% | {float(x['mean_excess_pct']):.2f} | {float(x['max_excess_pct']):.1f} | {float(x['mean_bits']):.1f} | {float(x['mean_utilization_pct']):.2f}% |\n"
 phases='; '.join(f"{x['phase']} {x['start_sorted_index']}–{x['end_sorted_index_inclusive']} ({x['frames']} frames)" for x in seg)
 report=f'''# 0c5b measured-CSI experimental report

## Objective and scope

This separate experiment evaluates rolling channel prediction, allocation, and scan-versus-heap execution on the genuine DICHASUS 0c5b measured CSI record. The original source data and 0c53/synthetic evidence were not modified. The new data are measured channel-sounder CSI, but the derived energy and SNR quantities are proxies, not RF transmit-energy measurements.

## Dataset and phases

The file contains {d['valid_records']:,} valid records with 32 antennas x 1,024 subcarriers, complex CSI, per-antenna SNR and CFO, GNSS position and uncertainty, and timestamps. All TFRecord CRCs passed; no exact duplicate CSI records were found. See `dataset_validation_report.md` for checksums and decoder details.

Approximate phases: {phases}. Phase detection uses smoothed GNSS displacement; channel power/SNR summaries were inspected as context but not used to force boundaries. GNSS coordinates are imprecise and do not establish exact position. The timestamp sequence was sorted because input record order was not chronological.

## Estimation, split and calibration

Each frame uses the preceding 20 CSI records to form a complex channel estimate. A scalar per-antenna SNR-derived noise proxy is used with a first-order numerator subtraction. This measures temporal CSI prediction error; it is **not** a pilot estimator and does not isolate receiver noise. The energy budget was chosen from early static-B training predictions to target five bits/tone.

Static B chronological blocks: training 20–99; calibration 100–179; validation 180–249 (reserved, not used to tune); final static-B evaluation 250–329. The later B-to-C movement (330–478) and static C (479–1210) are held-out temporal distribution-shift checks. These are phases of one recording, not independent sessions. Empirical margin selection screened 26 candidates using a Bonferroni-adjusted exact binomial bound; it selected {float(cfg['selected_empirical_margin']):.0%}. The nominal bound is shown for transparency only: overlapping rolling windows and temporal dependence invalidate an independent-binomial guarantee.

## Policy results

{table}
The calibrated policy selected a 0% margin because the calibration block had no observed proxy-energy violations and the zero-margin policy gave the highest bit yield among screened candidates. Consequently, its outcomes match plug-in. In movement, each policy recorded 5 violations in 149 frames; at static C, each recorded 9 in 732. Fixed 5% and 16% margins did not reduce event counts, although they reduced mean and maximum excess energy. At static B all policies had zero violations in 80 frames. This does **not** establish improved calibration; the empirical procedure did not choose a positive margin.

The excess magnitudes include extreme values (up to {max(float(x['max_excess_pct']) for x in rows):.1f}%) under this proxy. That is a failure signal, not a physical RF-energy finding. Block-bootstrap intervals in `policy_comparison.csv` resample 25-frame blocks within each phase; with one recording, they are descriptive and do not support population claims.

## Runtime and budget sweep

The runner benchmarked scan and heap on 36 measured CSI-derived 1,024-tone profiles with nine paired repetitions each; every sampled allocation agreed. `make_artifacts.py` adds 64/256/512/1,024-tone timings across phases and saves `scaling_benchmarks.csv`. Runtime is machine-specific. See Figures 2–4 and the raw `runtime_benchmarks.csv` / `budget_sweep.csv`; no expected speed-up is inserted into the measured CSV outputs.

## Figures

Seven figures are generated from saved output files: channel/allocation profiles, runtime/speed-up, measured scaling, budget sweep, CSI prediction error, risk/bit-yield, and phase generalisation. Figure 5 reports temporal CSI prediction error and is explicitly not labelled as pilot-count or noise-estimator accuracy. PNG and PDF versions are in `figures/`; the HTML dashboard is regenerated from the result tables.

## Research-integrity conclusions

- **VERIFIED:** authentic 0c5b CSI record; all 1,211 records decoded; CRC checks and file hash; approximate three-phase trajectory; algorithm execution; proxy calculations and reported results.
- **SUPPORTED:** scan/heap agreement and speed advantage on sampled actual CSI-derived gains; phase-specific proxy risk/bit-yield comparisons.
- **PARTIALLY SUPPORTED:** channel prediction across later temporal phases in one recording. The phase shifts are real in the measured trace, but not independent sessions.
- **NOT ESTABLISHED:** physical receiver-noise uncertainty, pilot-based risk calibration, independent-session generalisation, transfer to other environments, and RF transmit-energy violations.

## Direct answers

1. Empirical calibration did **not** reduce proxy violations: it chose 0% margin and matched plug-in. Fixed margins reduced severity but left event counts unchanged.
2. The 16% policy retained fewer bits; acceptability requires a system-level rate target not supplied here.
3. Static-B calibration did not control all movement/static-C proxy overspends: five and nine events were observed, respectively.
4. No independent session or broader environment generalisation is established.
5. Heap remained faster on sampled measured channel inputs; median phase-specific figures are in the runtime table/CSV. This is hardware and workload specific.
6. No policy is established as the best population risk-efficiency trade-off. In this one recording, plug-in/0% empirical has highest bit yield; fixed 16% lowers severity but not event frequency.
7. Results are defensible as a **single-record measured-CSI proxy study**, not a physical energy reliability study.

## Missing evidence

Actual transmitted pilot observations, noise-only measurements, independent reference channels, multiple independently recorded sessions/positions, and equipment/acquisition metadata beyond the dataset specification are absent. Those are required before claiming pilot/noise calibration, independent-session generalisation, or actual RF-energy compliance.
'''
 (R/'FINAL_RESEARCH_REPORT.md').write_text(report,encoding='utf-8')
 print('wrote dataset_validation_report.md and FINAL_RESEARCH_REPORT.md')
if __name__=='__main__':main()
