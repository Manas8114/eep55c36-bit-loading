# Final research study: recording-aware DICHASUS bit loading

## Abstract

We evaluated a scan-versus-heap bit-loading implementation and causal channel estimators on 10 locally available DICHASUS 0c5x recordings. The recording-aware pipeline validates each TFRecord and retains file/frame identifiers. The allocation model uses antenna 0 and a CSI/SNR-derived energy proxy; it is not calibrated to physical transmit power. All recordings are from one measurement campaign, so this is within-campaign recording/position transfer, not independent-campaign generalization. Temporal dependence and absent pilot/noise-only observations preclude a physical risk guarantee.

## Introduction and objectives

The study extends the synthetic scan/heap comparison to the complete locally available part of the DICHASUS 0c5x set. Objectives are to validate provenance and decoding, compare causal predictors and risk/utility policies, assess transfer between recordings and movement descriptions, and benchmark nominal allocators on identical measured-derived gains.

## Problem formulation

For per-tone integer bits b_i, gain g_i, gap Gamma and frame budget E_max, minimize no quantity directly; maximize sum_i b_i subject to sum_i (Gamma/g_i)(2^b_i-1) <= E_max, 0<=b_i<=bmax. The greedy marginal cost is (Gamma/g_i)2^b_i. This is optimal for the separable nominal objective, not for coupled risk constraints.

## Dataset provenance and processing

The source specification describes 18 records; 10 files are local and 8 are absent: dichasus-0c5d, dichasus-0c5e, dichasus-0c5f, dichasus-0c60, dichasus-0c61, dichasus-0c62, dichasus-0c63, dichasus-0c64. Official source: [DaRUS DOI 10.18419/DARUS-2186](https://darus.uni-stuttgart.de/dataset.xhtml?persistentId=doi%3A10.18419%2FDARUS-2186), CC BY 4.0; [DICHASUS record description](https://dichasus.inue.uni-stuttgart.de/datasets/data/dichasus-0c5x/). The 18-record sequence includes A/B/C/D/E/F/G/H/I paths and longer route recordings. This repository has c53–c5c only. Direct fetch from the official host could not be attempted because DNS/network access is blocked in this environment; no alternative source was substituted.

The loader validates each TFRecord length/payload CRC, decodes all records and feature shapes, checks finite real/imag CSI, SNR, CFO, timestamps and GNSS, hashes each raw file, stable-sorts frames within each recording, and never joins channel history across file boundaries. CSI shape is 32×1,024×2. The allocation experiment preselects antenna 0 because the original allocator models one channel vector; no spatial combining is asserted. Other antenna dimensions are preserved in the lazy loader and validated.

Campaign hierarchy: one 0c5x campaign; individual files are recordings; source descriptions plus cautious GNSS support phase labels; individual frames are dependent observations. The spec warns GNSS may drift by several metres. Mixed c5b/c5c boundaries are approximate; other phase labels use dataset descriptions rather than GNSS as precise ground truth.

## Channel estimation and calibration

At decision t, each estimator uses CSI indices strictly before t. Static uses first 20 frames; trailing-window variants use 5/20/50 earlier frames; EWMA uses alpha 0.1/0.3; change-reset detects a prior-frame log-power innovation relative to a threshold trained only on c53 and resets to a short history. Gain is debiased squared channel magnitude divided by median prior SNR-derived scalar noise proxy. Current CSI/SNR are held out for scoring. No transmitted pilots or independent noise-only observations exist.

The energy budget is frozen from the median c53 training gain profile to target five bits/tone: 328503 proxy units. Calibration is on c54, validation on c56, test recordings c55/c57/c58/c59/c5a/c5b/c5c. These are all within one campaign. Calibration target values 1%, 5%, 10% are design choices, not guarantees. A calibration method with too few independent recordings returns insufficient-data and falls back to 16%; the fallback is a comparator, not certified safe.

The legacy empirical screen may select zero because it maximizes bits among margins passing the calibration screen. That is not itself a code defect. The screen treats frames as independent and is not defensible here. The dependence-aware method explicitly refuses a formal selected bound from one calibration recording/campaign. Rolling and EWMA calibration use only outcomes from earlier frames; they are descriptive online policies.

## Experimental design and statistics

Chronology is sorted only inside each file. 20 initial frames are warm-up. Test performance is summarized by held-out recording, with specified train/calibration/validation/test recordings disjoint by file. This is not a leave-one-recording-out evaluation and no campaign holdout exists. Autocorrelation, rough AR(1) effective sample diagnostics, non-overlapping block bootstrap sensitivity and recording summaries are saved. Frame-wise binomial intervals are not used as inferential guarantees. Block results remain descriptive because blocks in one file are not proven independent.

## Results

Locally decoded recordings: 10; files described in spec: 18; campaign count: 1; total decoded frames: 5627. Scan and heap matched on 50/50 equivalence profiles; brute-force small-instance checks: 20 cases, 0 failures.

Policy-level risk/yield values are in risk_yield_frontier.csv; recording-level results are in policy_record_summary.csv. No estimate below should be read as a physical energy exceedance probability.

| Policy | Held-out recordings | Frames | Proxy violation rate | Mean bits | Mean proxy excess (averaged over all frames) |
|---|---:|---:|---:|---:|---:|
| block_prediction_bound_fallback | 7 | 794 | 0.756% | 5976.2 | 31.20% |
| change_reset_fixed_0.00 | 7 | 794 | 0.756% | 6318.3 | 35.65% |
| change_reset_fixed_0.05 | 7 | 794 | 0.756% | 6248.8 | 33.97% |
| change_reset_fixed_0.16 | 7 | 794 | 0.756% | 6082.4 | 31.20% |
| change_triggered_recalibration_target_0.01 | 7 | 794 | 0.756% | 6115.6 | 30.18% |
| change_triggered_recalibration_target_0.05 | 7 | 794 | 0.756% | 6177.9 | 31.70% |
| change_triggered_recalibration_target_0.10 | 7 | 794 | 0.756% | 6196.9 | 31.89% |
| ewma0.1_fixed_0.00 | 7 | 794 | 1.385% | 6415.9 | 51.79% |
| ewma0.1_fixed_0.05 | 7 | 794 | 1.385% | 6345.9 | 49.53% |
| ewma0.1_fixed_0.16 | 7 | 794 | 1.259% | 6178.8 | 45.84% |
| ewma0.3_fixed_0.00 | 7 | 794 | 3.904% | 8296.8 | 219.30% |
| ewma0.3_fixed_0.05 | 7 | 794 | 3.401% | 8223.2 | 213.17% |
| ewma0.3_fixed_0.16 | 7 | 794 | 3.275% | 8046.9 | 202.65% |
| ewma_calibration_target_0.01 | 7 | 794 | 0.756% | 6115.6 | 32.79% |
| ewma_calibration_target_0.05 | 7 | 794 | 0.756% | 6184.8 | 34.31% |
| ewma_calibration_target_0.10 | 7 | 794 | 0.756% | 6193.9 | 34.19% |
| legacy_empirical_target_0.01 | 7 | 794 | 0.756% | 5976.2 | 31.20% |
| legacy_empirical_target_0.05 | 7 | 794 | 0.756% | 6209.8 | 35.65% |
| legacy_empirical_target_0.10 | 7 | 794 | 0.756% | 6209.8 | 35.65% |
| rolling_empirical_target_0.01 | 7 | 794 | 0.756% | 6085.7 | 32.79% |
| rolling_empirical_target_0.05 | 7 | 794 | 0.756% | 6158.7 | 34.31% |
| rolling_empirical_target_0.10 | 7 | 794 | 0.756% | 6177.9 | 35.65% |
| static20_fixed_0.00 | 7 | 794 | 1.763% | 6944.6 | 16.86% |
| static20_fixed_0.05 | 7 | 794 | 1.763% | 6874.7 | 16.17% |
| static20_fixed_0.16 | 7 | 794 | 1.763% | 6706.7 | 13.46% |
| trailing20_fixed_0.00 | 7 | 794 | 0.756% | 6209.8 | 35.65% |
| trailing20_fixed_0.05 | 7 | 794 | 0.756% | 6141.0 | 33.97% |
| trailing20_fixed_0.16 | 7 | 794 | 0.756% | 5976.2 | 31.20% |
| trailing50_fixed_0.00 | 7 | 794 | 0.756% | 5036.5 | 1.96% |
| trailing50_fixed_0.05 | 7 | 794 | 0.756% | 4970.7 | 1.85% |
| trailing50_fixed_0.16 | 7 | 794 | 0.756% | 4814.0 | 1.64% |
| trailing5_fixed_0.00 | 7 | 794 | 4.912% | 8368.3 | 400.65% |
| trailing5_fixed_0.05 | 7 | 794 | 4.786% | 8295.7 | 393.13% |
| trailing5_fixed_0.16 | 7 | 794 | 4.408% | 8121.5 | 266.95% |

### Computational results

Equivalence profiles are recorded in algorithm_equivalence.csv. Timing rows include setup, use identical measured-derived gain vectors and budgets, and report repeated median/MAD in runtime_benchmarks.csv. Historical 13–14× figures remain in results/final/summary.csv; this experiment reports its own measurements rather than copying those values.

### Robust optimization

robust_optimisation_results.csv contains a small empirical-history scenario-CVaR spot check using preceding CSI frames only. It is an exploratory finite-scenario surrogate; samples are dependent and do not provide calibrated coverage. Existing synthetic branch-and-bound/MILP results remain a separate evidence strand.

## Literature and novelty

The heap optimization is standard priority-queue engineering. The defensible demonstrated contribution remains paired allocator equivalence/performance under a stated separable model, extended here to a reproducible within-campaign measured-CSI proxy investigation and explicit failure/uncertainty reporting. The literature review is in docs/final_literature_review.md; no claim of a novel calibration theorem is made.

## Limitations and conclusions

Only one campaign is represented. CSI/SNR proxies do not establish physical RF energy. GNSS phase boundaries are uncertain. Test recordings are few and not independent campaign replicates. Noise proxy may vary with channel power and reported SNR; no independent receiver noise estimate is available. Results support recording-level descriptive comparison, not deployment reliability. Stronger claims require instrumented pilot/noise measurements and multiple independent campaigns.

## Required research questions and evidence classifications

### Algorithm

**Does heap allocation preserve scan allocation? VERIFIED for tested inputs.** All saved measured profiles and random four-tone cases agree across scan, heap, list scan and threshold. This finite set does not prove bit-for-bit equivalence for every floating-point boundary case. **Is greedy optimal? VERIFIED for the stated separable nominal objective** because each tone has increasing marginal costs; this does not extend to coupled robust constraints. **Measured speed:** binary heap versus NumPy scan speed-up ranges from 0.11x to 14.18x across the recorded tone/budget workloads; median speed-up by tone count is 5.08x (64), 6.69x (256), 6.53x (512), and 7.19x (1,024). It slows down when few increments are affordable and heap/setup overhead dominates. These timings are machine-specific; historical synthetic 13–14x results are separate.

### Calibration and adaptive estimation

**Why did the prior 0c5b procedure choose 0%? VERIFIED:** no overspends appeared in its small calibration block, zero margin maximized bit yield, and a nominal iid screen passed; dependence and phase shift were not represented by that screen. **Was the objective improved? PARTIALLY:** the evaluation now reports event frequency, severity, utilization and bit yield and returns an insufficient-data status. The empirical candidate selector still maximizes bits subject to its nominal frequency screen; it does not directly optimize severity. **Did adaptation improve held-out behavior? PARTIALLY SUPPORTED:** policies differ in proxy violation frequency, mean excess and bits; no method has a defensible formal guarantee. Across 794 sampled held-out frames, the lowest observed violation rate is 6/794 (0.756%), yet proxy severity remains material. Trailing-50 policies show 1.64–1.96% mean excess averaged over all frames and 4,814–5,037 mean bits, while the 0-margin change-reset comparator shows 31.20% mean excess and 6,318 bits. This is a within-campaign trade-off, not proof of a generally superior method. A severity-versus-yield improvement is NOT ESTABLISHED; the current evidence does not justify a single risk-weighted selection rule. The c54 calibration set itself records 6/463 proxy violations at 0% and 4/463 at 10%; the nominal iid screen can select zero for 5% and 10% targets, while the dependence-aware selection reports insufficient independent recordings.**

### Measured channels and research quality

**Decoded recordings: VERIFIED** (10); **campaigns: VERIFIED** (one). Position and movement differences are SUPPORTED descriptively by recording/phase summaries; repeated-position consistency and cross-record calibration transfer are PARTIALLY SUPPORTED because labels are approximate and the channels are dependent. Physical RF energy, measured noise calibration and cross-campaign generalization are NOT ESTABLISHED. Synthetic noise/pilot claims remain SYNTHETIC. Missing eight official recordings are UNVERIFIABLE here because the official host could not be resolved from this environment.

The demonstrated addition over the original project is a unified, hash/CRC-validated, recording-aware evaluation of ten files, plus causal estimator/policy comparisons and explicit refusal of unsupported calibration claims. Heap acceleration is established engineering, not novelty. The work is a promising master's research foundation but is **not ready for academic submission** until the contribution is narrowed, literature review expanded and independently reviewed, additional campaigns and instrumented pilot/noise references are obtained, and the final design is preregistered. PhD suitability depends on adding a new methodological result and broader validation.

**Suggested title:** Recording-Aware Evaluation of Risk-Adaptive Discrete Bit Loading Under Channel Uncertainty: A DICHASUS CSI Proxy Study.

**Suggested abstract:** This work evaluates integer bit loading under uncertain channel estimates using a recording-aware analysis of ten locally available DICHASUS outdoor-campus recordings from one campaign. A binary-heap implementation preserves the tested allocation order of the standard marginal-cost greedy algorithm and reduces median runtime on measured-derived workloads at 64–1,024 tones, although small workloads can be slower. Causal static, trailing-window, exponentially weighted and change-triggered estimators are compared with fixed and empirical calibration policies using a CSI/SNR-derived energy proxy. The held-out policies exhibit a trade-off between bit yield and proxy overspend severity, while dependent frames and the single-campaign design prevent formal risk guarantees. The study contributes reproducible multi-recording evidence and an explicit account of calibration insufficiency; it does not establish physical RF-energy compliance or independent-campaign generalization.

## Reproducibility

Run from repository root: python experiments/final_research_study/run_all.py. Validated source files are never changed. The configuration, checksums, outputs, figures, dashboard and automated tests are in this directory. The run can be limited with --stage validate, analyze, figures, report, or verify. Large raw arrays are read lazily from local raw TFRecords and are not copied into Git.
