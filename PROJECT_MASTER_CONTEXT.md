# Project master context

Audit date: 2026-12-19. This describes the inspected working tree and supersedes older claims where they conflict with the more recent measured-CSI studies.

## Overview and model

This project studies integer bit loading for a discrete multitone (DMT/OFDM) link under an energy budget. Its original implementation change replaces a NumPy scan with a binary min-heap while preserving the greedy selection order. The repository adds synthetic estimation and risk studies, alternative optimization procedures, and measured-CSI proxy experiments.

For tone i, positive channel-to-noise gain g_i, SNR gap Gamma, and integer bits b_i, modeled energy is E_i(b_i;g_i)=(Gamma/g_i)(2^b_i-1), and E(b;g)=sum_i E_i. The main objective is maximize sum_i b_i subject to E(b;g)<=E_max, b_i in {0,...,b_max}. Main settings use Gamma=10^(9.8/10), bmax=15. g_i and energy are normalized/model quantities. In measured studies, energy is a proxy, not joules or measured transmitter power. Tones are separable; no crosstalk or coupled constraints are modeled.

The marginal cost is Delta_i(b_i)=(Gamma/g_i)2^b_i. It doubles after each bit. Repeatedly choosing the cheapest currently eligible increment maximizes bit count for this separable discrete-convex objective; the algorithm stops when the cheapest next increment exceeds remaining budget or all tones hit bmax. This is optimal only for the stated model, not for unmodeled coding, crosstalk or risk constraints.

## Algorithms

* src/baseline.py: NumPy argmin scan; O(N) selection per bit, O(NB) total for B increments; O(N) memory.
* src/modified.py: binary heap (cost,index), O(N) heapify + O(log N) per update/pop; O(N+B log N) total and O(N) memory. Python tuple ordering breaks exact ties by lowest tone index, matching NumPy argmin's first-index rule. Both use binary64 initialization and doubling. Tests and saved experiments agree for tested cases; _tie_check.py documents 23 expected ±1-ulp differences from an exact Fraction oracle, distinct from infeasible overbuy.
* src/modified.py also includes a Python-list scan ablation to separate heap effects from NumPy vectorization.
* src/threshold.py is a separate vectorized threshold/bisection allocator with floating boundary caveats.
* src/robust.py implements posterior gain scenarios, empirical upper CVaR, greedy scenario-CVaR, a small-tone branch-and-bound reference and SciPy/HiGHS MILP for the finite-scenario surrogate. CVaR feasibility applies to supplied scenarios, not unknown true-channel risk.

Heap use is a standard data-structure optimization, not a novelty claim.

## Synthetic channel and calibration

src/data.py draws eight circular complex Gaussian taps with normalized powers proportional to exp(-l/delay_decay), FFTs them into tones, adds independent complex Gaussian unit-pilot noise, averages P pilots for h_hat, and estimates per-tone noise from P independent noise-only observations. It produces true, naive, numerator-debiased, pooled-denominator and optionally smoothed-denominator gain estimates. Subtracting expected pilot-noise power does not make the random ratio unbiased because the denominator is noisy and estimates are clamped.

run_margin_calibration.py screens 26 margins using Wilson upper bounds on seeds 4000–4099 and selects highest calibration bit yield among candidates passing a 10% screen. Those candidatewise bounds are not simultaneous post-selection guarantees. run_crc_margin_calibration.py applies (n*risk+1)/(n+1), whose risk guarantee is marginal across exchangeable random calibration samples and a new case, not conditional on this realized sample. Its fresh nominal test reports 121/1000 violations. run_simultaneous_margin_calibration.py uses Bonferroni-adjusted one-sided exact binomial bounds over 51 candidates; its scope assumes iid synthetic cases from the same distribution. It does not cover shift or model misspecification. Frozen v2 has 97/1000 violations when evaluation noise variance shifts to .3.

The 0c5b procedure chose 0% because the 80-frame static-B calibration block had no observed proxy violations, zero margin produced the most bits, and its nominal binomial screening bound passed the threshold. No wrong sign or threshold implementation defect was identified as the cause. The selection objective is inadequate evidence for real risk: rolling windows make frames dependent, invalidating independent-binomial bounds. The choice did not transfer to movement or static C.

## Data inventory

data/dichasus/MANIFEST.TXT lists ten DICHASUS 0c5x outdoor-campus TFRecords (0c53–0c5c). Exact individual specs are absent for most records. Only 0c53 and 0c5b have local experiment validation/reporting.

| Record | Verified details | Limitation |
|---|---|---|
| 0c53 | 81,415,610 bytes; 310 snapshots, 32x1024 complex CSI, static transmitter A, 26.4 s. Local SHA256 in data/measured/dichasus-0c53/PROVENANCE.md. | First 20 CSI frames are consecutive sounder snapshots, not transmitted pilots; scalar SNR-derived noise proxy; one session. |
| 0c5b | 318,046,141 bytes; SHA256 263d0a77696727c9ff973090d2c74e085dc34171876c1eeb05533eb5ebe3d082; 1,211 valid records, 32x1024x2 float32 CSI and features CSI/SNR/CFO/GNSS position/stddev/time; TFRecord CRCs passed; carrier 1.272 GHz, bandwidth 50 MHz. | GNSS drift can be metres; phases approximate; derived energy/noise are proxies; one recording. |
| 0c54–0c5a, 0c5c | Raw DICHASUS family files and manifest present. | Record counts, specs, hashes and analyses not verified here. |
| Synthetic | Generated by src/data.py; results under synthetic result families. | Simulated, not measurement. |

Neither measured trace contains controlled pilot observations and independent noise-only sample arrays for the synthetic estimator. CSI, SNR, CFO and GNSS are not substitutes.

## 0c5b protocol and outcomes

experiments/real_calibration_0c5b/run_all.py validates file hash/CRC, sorts timestamps because source order is not chronological, labels approximate phases using smoothed GNSS, uses the preceding 20 CSI frames for an estimate and an SNR-derived scalar noise proxy. Phase lengths: static B 330, movement B-to-C 149, static C 732; total 1,211. Calibration uses B indices 100–179; validation 180–249; held-out B 250–329; movement 330–478; C 479–1210. Held-out total: 961 frames.

Empirical policy selected 0% and matches plugin: violations 0/80 B, 5/149 movement (3.36%), 9/732 C (1.23%). Fixed 5% and 16% have the same event counts; 16% reduces mean/max proxy overspend but also bits. Movement mean excess is 12.99% plugin vs 10.66% at 16%; C is 20.23% vs 14.43%. Extreme proxy overspends exceed 3,500%; not a physical RF-energy finding. A static-B validation p90 prediction-error bound covers 71.1% movement and 85.1% C. Lag-1 antenna-0 power correlation is ~0.93 movement; rough AR(1) effective N ~5, not 149 independent trials.

The 0c5b runtime runner used 36 CSI-derived 1,024-tone profiles and nine paired repeats; all sampled allocations agreed. It is machine-specific. The older 0c53 report gives ~13x scan/heap on one trace. Synthetic 13–14x comes from paired timing on a recorded Windows/AMD setup; tiny rho=.01 is 1.16x, CI [.96,1.40], not a reliable gain.

## Research history and validity

1. Original synthetic scan/heap comparison: run_experiments.py, configs/final.json, results/final, report/report.tex.
2. Estimator, threshold and timing extensions: run_improvements.py, src/data.py, src/threshold.py, figures 6–11.
3. Posterior/CVaR work: src/robust.py, run_robust_experiments.py, results/robust.
4. Heuristic, CRC, simultaneous and SNR-envelope calibration: dedicated drivers and frozen v1/v2 results.
5. Measured 0c53 proxy: run_measured_csi_probe.py, results/measured_csi_0c53.
6. Measured 0c5b proxy: experiments/real_calibration_0c5b.

Computational validation, measured CSI input testing, proxy risk screening and generalization are distinct. VERIFIED: 0c5b identity/hash, 1,211 decoded rows, shapes/features/CRC, phase totals and raw-policy counts; 0c53 provenance and recorded 310/290-frame protocol; saved synthetic outputs; scan/heap sampled agreement. SUPPORTED: heap is faster on saved workloads; tested synthetic calibration reduces violations for some declared distributions. PARTIAL: later-phase prediction within one trace and proxy severity reduction. NOT ESTABLISHED: physical transmitter energy, measured noise calibration, independent-session generalization or deployment risk. SYNTHETIC: pilot/noise and true-channel evaluations in src/data.py. UNVERIFIABLE: Git history (no .git), other eight records' metadata, full machine metadata for current 0c5b. MISLEADING: calling measured proxy energy physical RF energy, dependent frames independent reliability trials, heap novel/universal, or synthetic guarantees transferable to DICHASUS.

Frozen synthetic environment: Python 3.14.3, NumPy 2.5.3, Matplotlib 3.11.2, Windows 11 build 26300, AMD64 Family 23 Model 160, eight logical CPUs; perf_counter, GC disabled, one warmup, five repeats, paired ratios. requirements.txt pins NumPy/Matplotlib/pytest and declares SciPy and google-crc32c. Current audit tests ran on Windows Python 3.13. Root has no .git; README and project notes have historical inconsistencies; `run_all.cmd` is present but is Windows-specific and does not execute the final multi-recording study. No Git history is present.

## Thirty audit questions: brief answers and evidence

1. Maximize integer bits under separable energy cap: src/baseline.py, docs/model_note.md.
2. Max sum b_i subject to sum (Gamma/g_i)(2^b_i-1)<=Emax.
3. Repeated NumPy argmin of eligible marginal costs: src/baseline.py.
4. Heap stores next costs; same objective/stop rule: src/modified.py.
5. Same recurrence and lowest-index ties; tests/output agree; float edge cases remain.
6. Scan O(NB); heap O(N+B log N); threshold roughly O(NI+Nbmax).
7. Positive finite gains/gap; nonnegative finite budget; integer 0..bmax; no coupling.
8. Gap-energy model, separability; measured noise is scalar proxy.
9. Genuine DICHASUS records 0c53–0c5c; only 0c53/0c5b analyzed locally.
10. Synthetic runtime cohorts from src/data.py.
11. 0c53: 310 snapshots, 32x1024 CSI, 26.4s, static A; provenance file.
12. 0c5b: 1,211 valid 32x1024 complex CSI, six features; 1.272 GHz/50 MHz; dataset_validation.json.
13. CSI measured; SNR/CFO/time/GNSS context, not pilot/noise-only truth.
14. Controlled transmitted pilots and independent noise-only samples absent.
15. Channel variation measured; physical energy compliance/noise calibration not established.
16. Synthetic original supports allocation equivalence and timing under simulator.
17. 0c53: 0/290 proxy violations per policy, complete allocation agreement; single static trace.
18. 0c5b: 0% margin; 5/149 movement and 9/732 C violations; 16% lowers proxy severity and bits.
19. Zero margin: no calibration events, best yield and passed screen; dependent data invalidate binomial guarantee; no sign bug found.
20. Coverage drop: static-B threshold under phase/channel shift; cause not isolated.
21. ~13x is machine/workload-specific scan/heap timing.
22. Synthetic iid intervals only under generator assumptions; exact bound same-distribution scope.
23. Measured frame outcomes and within-record bootstrap are descriptive.
24. Need pilot/noise reference, independent sessions, session splits, preregistered targets and external comparison.
25. Largest limit: no measured pilot/noise ground truth or independent sessions.
26. Broaden correctness/boundary tests and compare heap/threshold/compiled methods without changing objective.
27. Decode remaining records, define sessions, preregister held-out sessions and causal adaptive-estimator test; ideally collect pilot/noise reference.
28. Publishable calibration: valid observation model, independent units, target, dependence-valid selection, fresh external test and uncertainty.
29. Independent generalization: several independent sessions/positions/campaigns and grouped held-out evaluation.
30. Strongest contribution: tested scan/heap speed and correctness for separable greedy model, synthetic calibration comparisons, honest measured-CSI proxy/failure evidence. Not a physical risk guarantee or new theorem.

See PROJECT_FILE_MAP.md, PROJECT_RESULTS_REGISTER.md, PROJECT_RESEARCH_ROADMAP.md and PROJECT_REPRODUCIBILITY_GUIDE.md.

## Final recording-aware study update (2026-12-19)

The newer independent run under `experiments/final_research_study/` supersedes the older inventory status above: the complete copied `experiments/real_calibration_0c5b/spec.json` describes 18 files, of which all 10 local 0c53–0c5c recordings were decoded and validated in this run. Eight (0c5d–0c64) remain missing. Official metadata and CC BY 4.0 were checked; direct download was blocked by DNS/network restrictions, so no substitutes were used. All 10 have matching official record counts and SHA256 values in `dataset_provenance.json`. Total: 5,627 frames; one campaign; raw timestamps are nonmonotone in files and chronology is sorted within each file only.

The independent study adds `dataset_loader.py`, recording/phase-aware splits, causal static/trailing/EWMA/change-reset predictors, calibration and proxy policy comparisons, descriptive dependence diagnostics, scenario-CVaR spot checks, timings, tests, seven figure pairs, dashboard and a generated report. Its scalar allocator input is antenna-0 CSI with a reported-SNR-derived noise proxy; no physical RF energy or measured independent receiver noise is available. The final study reports 6/794 observed proxy violations for the least violating held-out policy families, but one campaign and temporally dependent frames prohibit interpreting this as a risk guarantee. Heap/scan agreement was observed in 50 measured profiles and 20 small random cases; brute-force checks had zero failures. See the final report and results register for exact outputs and evidence labels.

This strengthens master's-level evidence and reproducibility but does not establish academic-submission readiness: independent campaigns and pilot/noise-reference measurements are still required. The literature comparison in `docs/final_literature_review.md` identifies the heap as established engineering rather than novelty.


## Final manuscript preparation update (2026-12-20)

`paper/final_manuscript/` now contains the claims-checked revised source, four selected figure pairs and source tables, `BUILD_LOG.md`, and `CLAIMS_CONSISTENCY_REPORT.md`. `paper/supervisor_review/` contains the summary, contribution statement, checklist, limitations, reproduction instructions and an unsent email draft. The root audit and claims register remain intact. The local TeX build remains blocked before document processing by MiKTeX registry access denial; no verified manuscript PDF exists. A new portable `run_research.cmd` defaults to tests plus read-only study verification; full regeneration requires explicit `RUN_FULL_STUDY=1`.


Manuscript-preparation correction: the source CSV gives paired-runtime median factors 4.97x/6.62x/6.24x/7.79x and range 0.08x-16.76x; earlier generated-report factors did not match. See `experiments/final_research_study/RUNTIME_SUMMARY_ERRATUM.md`.
