# 0c5b measured-CSI experimental report

## Objective and scope

This separate experiment evaluates rolling channel prediction, allocation, and scan-versus-heap execution on the genuine DICHASUS 0c5b measured CSI record. The original source data and 0c53/synthetic evidence were not modified. The new data are measured channel-sounder CSI, but the derived energy and SNR quantities are proxies, not RF transmit-energy measurements.

## Dataset and phases

The file contains 1,211 valid records with 32 antennas x 1,024 subcarriers, complex CSI, per-antenna SNR and CFO, GNSS position and uncertainty, and timestamps. All TFRecord CRCs passed; no exact duplicate CSI records were found. See `dataset_validation_report.md` for checksums and decoder details.

Approximate phases: static_B 0–329 (330 frames); moving_B_to_C 330–478 (149 frames); static_C 479–1210 (732 frames). Phase detection uses smoothed GNSS displacement; channel power/SNR summaries were inspected as context but not used to force boundaries. GNSS coordinates are imprecise and do not establish exact position. The timestamp sequence was sorted because input record order was not chronological.

## Estimation, split and calibration

Each frame uses the preceding 20 CSI records to form a complex channel estimate. A scalar per-antenna SNR-derived noise proxy is used with a first-order numerator subtraction. This measures temporal CSI prediction error; it is **not** a pilot estimator and does not isolate receiver noise. The energy budget was chosen from early static-B training predictions to target five bits/tone.

Static B chronological blocks: training 20–99; calibration 100–179; validation 180–249 (reserved, not used to tune); final static-B evaluation 250–329. The later B-to-C movement (330–478) and static C (479–1210) are held-out temporal distribution-shift checks. These are phases of one recording, not independent sessions. Empirical margin selection screened 26 candidates using a Bonferroni-adjusted exact binomial bound; it selected 0%. The nominal bound is shown for transparency only: overlapping rolling windows and temporal dependence invalidate an independent-binomial guarantee.

## Policy results

| Phase | Policy | Frames | Violations | Rate | Mean excess % | Max excess % | Mean bits | Mean utilisation % |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| static_B | plugin | 80 | 0 | 0.00% | 0.00 | 0.0 | 7547.9 | 9.29% |
| static_B | fixed_5pct | 80 | 0 | 0.00% | 0.00 | 0.0 | 7474.3 | 8.83% |
| static_B | fixed_16pct | 80 | 0 | 0.00% | 0.00 | 0.0 | 7298.1 | 7.79% |
| static_B | empirical_calibrated | 80 | 0 | 0.00% | 0.00 | 0.0 | 7547.9 | 9.29% |
| moving_B_to_C | plugin | 149 | 5 | 3.36% | 12.99 | 667.6 | 5523.8 | 22.96% |
| moving_B_to_C | fixed_5pct | 149 | 5 | 3.36% | 12.28 | 627.8 | 5456.4 | 21.93% |
| moving_B_to_C | fixed_16pct | 149 | 5 | 3.36% | 10.66 | 549.6 | 5296.0 | 19.59% |
| moving_B_to_C | empirical_calibrated | 149 | 5 | 3.36% | 12.99 | 667.6 | 5523.8 | 22.96% |
| static_C | plugin | 732 | 9 | 1.23% | 20.23 | 3547.2 | 5216.7 | 28.32% |
| static_C | fixed_5pct | 732 | 9 | 1.23% | 19.33 | 3414.2 | 5150.0 | 27.07% |
| static_C | fixed_16pct | 732 | 9 | 1.23% | 14.43 | 2587.8 | 4990.7 | 21.44% |
| static_C | empirical_calibrated | 732 | 9 | 1.23% | 20.23 | 3547.2 | 5216.7 | 28.32% |

The calibrated policy selected a 0% margin because the calibration block had no observed proxy-energy violations and the zero-margin policy gave the highest bit yield among screened candidates. Consequently, its outcomes match plug-in. In movement, each policy recorded 5 violations in 149 frames; at static C, each recorded 9 in 732. Fixed 5% and 16% margins did not reduce event counts, although they reduced mean and maximum excess energy. At static B all policies had zero violations in 80 frames. This does **not** establish improved calibration; the empirical procedure did not choose a positive margin.

The excess magnitudes include extreme values (up to 3547.2%) under this proxy. That is a failure signal, not a physical RF-energy finding. Block-bootstrap intervals in `policy_comparison.csv` resample 25-frame blocks within each phase; with one recording, they are descriptive and do not support population claims.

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
