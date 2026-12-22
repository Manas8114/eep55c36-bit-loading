# Project results register

CSV results are verified against saved files. Synthetic and measured rows answer different questions.

| Result | Data/configuration | Outcome/evidence | Status and limit |
|---|---|---|---|
| Synthetic scan/heap agreement | configs/final.json paired synthetic channels | results/final/summary.csv shows agreement 1.0 in saved cases. | Verified for tested cases; floating point proof limits documented. |
| Synthetic heap timing | Frozen Windows 11, AMD Family 23 Model 160, 8 logical CPUs; perf_counter, GC disabled, one warmup/five repeats | Main true-gain speed-up 13.33x/13.75x/14.01x at N=64/256/1024; N=4096 16.70x. Tiny rho=.01: 1.16x, CI [.96,1.40]. | Supported, machine-specific; results/final/summary.csv and environment.json. |
| Synthetic estimation stress | 30 fresh synthetic cases, rho=40 | At 20 pilots mean overspend ~8.9%, 30/30 over budget in final summary; 100 pilots reduce but do not eliminate. | Simulator-specific. |
| Heuristic margin | 64 tones/rho10/P20, test seeds 5000–5999 | calibrated 29/1000; fixed 5% 169/1000; CVaR 55/1000 nominal. | Verified; calibration candidate Wilson bounds are not simultaneous. |
| CRC margin | 100 calibration, 1,000 nominal test | CRC 121/1000; fixed 5% 171/1000; CVaR 55/1000. | Verified; CRC scope is marginal, not conditional on this calibration draw. |
| Simultaneous margin | 100 calibration/1,000 test, P20 | 11/1000 nominal; fixed 5% 154/1000; CVaR 62/1000. Independent calibration replication also 11/1000. | Verified under iid same synthetic distribution only. |
| Noise shift | Frozen v2, evaluation variance .3 | 97/1000, 9.7%, Wilson interval about 8.0–11.7%. | Verified shift boundary for that condition. |
| SNR envelope | 100 calibration, 1,000 per variance .1/.2/.3 | Envelope margin rows 0/1000, 4/1000, 8/1000. | Verified for declared synthetic envelope only. |
| Robust CVaR | Scenario posterior, nominal and mismatch settings | Stored greedy/exact/MILP results; docs/research_roadmap.md reports small 20-case validation agreement with branch-and-bound mean bits. | Partial; finite scenario model and small sample. |
| Measured 0c53 | First 20 CSI frames, next 290; 1,024 tones | plugin 0/290, fixed5 0/290, imported16 0/290; mean bits 5120/5050/4882; agreement 1. | Verified single-record proxy; docs/measured_csi_probe.md and results/measured_csi_0c53. |
| 0c5b decode | DICHASUS 0c5b | 1,211/1,211 valid, 32x1024x2, CRC valid, SHA256 263d0a...e082. | Verified; dataset_validation.json. |
| 0c5b phases | Sorted timestamp trace, approximate GNSS | 330 static B, 149 movement, 732 static C. | Totals verified; phase truth approximate. |
| 0c5b margin/violations | B cal 100–179, validation 180–249, B holdout 250–329, move 330–478, C 479–1210 | Margin 0%; plugin/empirical violations 0/80, 5/149, 9/732; fixed margins same counts. | Verified for dependent one-record proxy; not a risk guarantee. |
| 0c5b yield/severity | Same | Movement bits 5523.8 plugin vs 5296.0 fixed16; proxy excess 12.99% vs 10.66%. C: 5216.7 vs 4990.7 bits; excess 20.23% vs 14.43%. | Verified, not RF energy. |
| 0c5b prediction | Static-B validation p90 threshold | Coverage 88.7% static B, 71.1% movement, 85.1% static C. | Verified within trace; shows phase-transfer weakness. |
| 0c5b dependence | Antenna-0 power | Lag-1 correlation .936 B, .934 movement, .648 C; rough effective N 10.9, 5.0, 156.4. | Diagnostic only, not a formal sample size. |
| 0c5b timing | 36 measured CSI-derived N=1024 profiles, 9 paired repeats | Every sampled scan/heap allocation agreed. | Supported, hardware-specific. |

## Claim boundaries

Synthetic seeds are simulated independent realizations under a known generator; intervals do not transfer to measured CSI. Measured 0c53/0c5b are genuine CSI, but derived energy/noise are proxies. Heap speed validates computation, not the physical model. Frame outcomes within one recording do not establish independent-session generalization. Frozen v1/v2 manifests are archival integrity records; no local Git history exists.

## Independent final DICHASUS study

| Result | Data/configuration | Outcome/evidence | Status and limit |
|---|---|---|---|
| Dataset inventory and source validation | Copied 0c5x specification, local raw files, `experiments/final_research_study/config.json` | 18 described; 10 local decoded; 8 unavailable (0c5d–0c64); 5,627 valid TFRecords; all local file counts agree with the official point counts; SHA256/CRC/shape checks saved. | VERIFIED for local files. Official source download was blocked by DNS/network restrictions. |
| Acquisition hierarchy | Same | 10 recordings, 14 annotated phase segments, one measurement campaign. | VERIFIED hierarchy; phase boundaries partly approximate; no campaign-level generalization. |
| Nominal algorithm equivalence | 30 measured profiles and 20 random four-tone cases | Scan/heap/list/threshold agree in all 50 profiles; brute-force optimum test 20/20 passed. | VERIFIED on tested inputs, not a proof over all floating-point inputs. Greedy optimality is for the stated separable nominal objective. |
| Measured-workload timing | Same CSI-derived profiles; N=64, 256, 512, 1,024; three repeats; includes setup | Median paired workload ratios by N: 4.97x, 6.62x, 6.24x, 7.79x. Saved paired-ratio range 0.08x-16.76x. The previous report summary factors did not match the CSV; see the runtime erratum. | Machine-specific; tiny budgets/setup overhead can make heap slower. Separate from historical synthetic 13-14x. |
| Held-out proxy policies | Test recordings 0c55, 0c57–0c5c; 794 sampled frames; one campaign | Lowest observed frequency 6/794 (0.756%) in several policy groups. Trailing-50 fixed margins: mean excess over all frames 1.64–1.96%, 4,814–5,037 mean bits; change-reset 0%: 6,318 bits and 31.20% mean excess. | Descriptive CSI/SNR energy proxy. Policy-dependent severity/yield trade-off; no independent-trial risk claim. |
| Calibration screen | 0c54, 463 scored frames; margins 0%, 5%, 10%, 16%, 25%, 40%, 50% | At 0%: 6 violations (1.30%); 10%: 4 (0.86%); the nominal iid screen selects 0 for 5% and 10% targets. Dependence-aware status: insufficient independent recordings; 16% is an explicit fallback/comparator. | VERIFIED arithmetic; frame independence is untenable and block resampling is descriptive, so no formal calibration guarantee. |
| Adaptive estimation and shift | Causal per-file history, antenna 0, prior CSI/SNR only | Static/trailing/EWMA/change-reset outputs and error/dependence diagnostics saved for all 10 files. | PARTIALLY SUPPORTED within one campaign; no physical noise ground truth or external campaign. |
| Scenario CVaR spot check | 7 held-out recordings, 32 preceding CSI scenarios per sampled frame | Saved exploratory finite-history comparisons. | NOT a CVaR guarantee; dependent finite scenarios. |
| Artifacts and tests | New independent runner and test suite | 7 figure pairs (14 files), dashboard, CSV/JSON artifacts, generated report; root pytest and study tests passed. | VERIFIED generation/consistency checks. Pytest emits a fixture-scope deprecation warning; study tests also emit a Windows pyreadline cleanup warning after success. |

Exact evidence files are under `experiments/final_research_study/`: `dataset_inventory.csv`, `dataset_provenance.json`, `recording_metadata.csv`, `phase_annotations.csv`, `split_manifest.json`, `calibration_results.csv`, `policy_frame_results.csv`, `policy_record_summary.csv`, `risk_yield_frontier.csv`, `adaptive_estimation_results.csv`, `runtime_benchmarks.csv`, `algorithm_equivalence.csv`, `algorithm_validation.json`, `robust_optimisation_results.csv`, and `statistical_analysis.json`. The report/dashboard are generated from these saved results by `run_all.py`.


## Manuscript-preparation freeze and correction

No experimental results were changed in manuscript preparation. Pre-edit SHA-256 values for the principal final-study artifacts are recorded in `paper/final_manuscript/BUILD_LOG.md`; claims are cross-checked in `paper/final_manuscript/CLAIMS_CONSISTENCY_REPORT.md`. Complexity, speed-up figures, 50/50 tested agreement, 20-case brute-force results, data scope, proxy violation range, 0c5b phase counts, floating-point caveat and non-overlapping bootstrap wording were checked against this register and the underlying outputs.
