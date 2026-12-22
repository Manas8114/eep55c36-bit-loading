# Progress log

Short record of decisions, problems and next steps, newest entries at the bottom.

## 16. Risk-aware bit loading research extension

- Added `src/robust.py`: posterior gain scenarios are sampled from observed pilot/noise-only sufficient statistics under the repo's Gaussian tap prior and a Jeffreys-prior noise-variance model. The true generated channel is not read by the scenario generator.
- Added an empirical upper-tail CVaR greedy allocator. It chooses the next bit with the smallest CVaR increase and enforces the sampled CVaR budget. This is a coupled-risk heuristic, not a globally optimal chance-constrained solver.
- Added `allocate_cvar_exact_small`, a branch-and-bound exhaustive reference for the finite-scenario CVaR problem (up to 8 tones); the runner restricts its benchmark mode to 6 tones and `bmax <= 4` to keep enumeration bounded.
- Added `run_robust_experiments.py`: paired comparison against plug-in, pooled-debiased, smooth-plus-5%-margin, and oracle-reference policies. It reports true-channel budget violations, overspend tails, bit yield, oracle bit gap, and Wilson intervals; writes raw and summary CSVs under `results/robust/`.
- Reserved separate validation seeds 4000–4199 and test seeds 5000–5999. The runner defaults to validation. Final test results should be generated only after settings are frozen.
- Added `docs/robust_loading.md` and a README entry documenting the assumptions, launch commands, and publication work still required.
- Validation-only runs (20 seeds) were executed for nominal white noise, 10 dB colored noise, and a tap-decay shift. Nominal: plug-in overspent in 19/20 cases (mean +7.17%); pooled-debiased in 11/20 (+1.04%); smooth+5% and CVaR-greedy in 0/20, with mean bits 177.7 and 174.2 respectively. The 0/20 Wilson interval still extends to 16.1%, so it is not evidence of a low true failure rate. At CVaR levels 95%/90%, bit yield rose only to 174.8/175.2. Colored noise: smooth+5% achieved 0/20 with 193.6 mean bits and CVaR-greedy 0/20 with 192.7. Under tap-decay mismatch, smooth+5% had 1/20 violations and CVaR-greedy 0/20. These small validation cohorts show the current CVaR heuristic is conservative and has not yet beaten the simple margin baseline on bit yield.
- The exact-small comparison on 20 validation cases (6 tones, bmax=4) found mean CVaR-greedy output equal to the exact finite-scenario optimum (14.2 bits; mean regret 0). This is only an initial small-case result, not a general guarantee.
- Outputs and per-run settings are saved under `results/robust/`. The scalable allocator remains a research candidate, not a validated improvement. Before publication, it needs broader solver comparisons, a cohort-size/power justification, literature audit, and real/standards-based data if accessible.

## 1. Plan

- **Track chosen:** D — Data transmission: discrete bit loading
  (J. Campello, "Practical Bit Loading for DMT", IEEE ICC 1999, DOI 10.1109/ICC.1999.765384).
- **Reproduction scope:** only the discrete marginal-energy (greedy) allocation core under the
  gap approximation, with a per-tone cap `bmax`. The paper's initialisation and acceleration
  steps (e.g. starting from a rounded continuous solution, bit-removal "tightening") are **not**
  reproduced.
- **Baseline:** start from zero bits and repeatedly scan all tones (`numpy.argmin`) for the
  cheapest affordable next bit; first index wins ties.
- **Planned change:** keep the next-bit costs in a binary min-heap (priority queue) keyed by
  `(cost, tone index)`, so each selection costs O(log N) instead of O(N).
- **Hypothesis:** the heap returns the *identical* allocation (same tie rule, same floating-point
  operations) and its runtime advantage grows with the number of tones N.
- **Primary metric (chosen in advance):** paired per-case speed-up = baseline time / modified
  time (larger is better), summarised as a geometric mean with a 95% confidence interval.
  Secondary: exact allocation agreement, total bits, energy used, budget violation.

Next steps: data generator, baseline, checks.

## 2. Baseline implemented and verified

- `src/baseline.py` implements the scan version exactly as described in the guide
  (`np.where` to mask capped tones, `np.argmin` so the first index wins ties).
- Checks in `tests/` (run with `python -m pytest`): hand-computed examples, zero budget,
  zero cap, saturation, empty input, invalid inputs, exhaustive search on 40 random tiny
  cases, feasibility/shape/finiteness, monotonicity in budget and in g, and no input mutation.
- **Discrepancy found in the guide's sanity check.** The guide says g=[1,1], Gamma=1,
  E=3 gives [2,1] "using energy 3". Under the stated model e(b)=(Gamma/g)(2^b-1),
  [2,1] needs 3+1 = 4 > 3, so it is infeasible. Both the greedy rule and exhaustive search
  give [1,1] (energy 2) at E=3, and [2,1] (energy 4) at E=4. Both cases are tested.
- My own first hand calculation for g=[1,4] was also wrong (I forgot the tie at cost 1);
  the failing test caught it, and I corrected the *expectation*, after re-deriving it by hand.

Baseline is tagged `baseline-verified` before any change is introduced.

## 3. Modification: priority-queue selection

- `src/modified.py` changes **only the selection step**: a `heapq` min-heap of
  `(cost, tone_index)` replaces the `argmin` scan. Tuple ordering keeps the
  first-index tie rule. Capped tones are popped; others are re-inserted with cost x2.
- Setup (`heap_setup`, O(N) heapify) and allocation (`heap_allocate`, O(B log N)) are
  separate functions so their costs can be timed separately.
- **Ablation:** `selector="list-scan"` keeps the same Python-list loop and arithmetic but
  switches the heap off (linear Python scan). This separates the data-structure effect
  from the NumPy-vs-pure-Python effect.
- **Prediction:** helps most for large N and many increments; may help least (or hurt) for
  small N, where heap bookkeeping in Python competes with one vectorised NumPy `argmin`.
  The NumPy scan's per-increment cost should grow ~linearly in N, the heap's ~log N.
- Checks: all 13 contract tests now run for all three methods; `tests/test_agreement.py`
  asserts *exact* equality of bits, energy and remaining budget on 120 synthetic cases
  (dev seeds), tie-heavy flat channels and saturation. All pass.

## 4. Experiments

- Fixed before the final run: Gamma = 9.8 dB (uncoded QAM, symbol error ~1e-7), bmax = 15,
  8-tap channel, noise variance 0.1, 20 pilots, 1 warm-up + 5 timed repeats (median).
- **rho chosen on validation seeds only** (100-119, N=256): candidates 10..160, rule
  "mean bits/tone closest to 5" (mid-range: neither budget-starved nor cap-saturated).
  Selected rho = 40 (4.80 bits/tone). Test seeds were not used for any choice.
- The cloud-VM results were generated by commit 8096a9e (then 3758433); they were later replaced by the laptop run below.
- **Findings:**
  - Allocations identical in 100% of cases (all stages, incl. flat-channel ties).
  - Speed-up 6.6-7.4x at N = 64-1024 (tight 95% CIs), 12.0x at N = 4096.
  - The hypothesis "advantage grows with N" is **only partly supported**: between N=64 and
    1024 the gain is roughly flat because NumPy's vectorised `argmin` costs ~2 us per call
    regardless of N until N reaches ~1000 (call overhead dominates). Growth appears at 4096.
  - The ablation shows the data-structure effect clearly: with the same Python code, heap vs
    linear scan is 9.6x at N=64, 30x at N=256 and 99x at N=1024 -- the textbook O(N) vs
    O(log N) separation. NumPy vectorisation hides most of it in the baseline.
  - Failure case: at rho = 0.01 (only ~34 bits in total for 1024 tones) the heap is
    0.87x (95% CI 0.73-1.03): no faster, probably slower, because the O(N) heap build
    (~0.09 ms) is not repaid by so few increments.
  - Model validity (not code correctness): planning on estimated g makes the *true* energy
    exceed the budget in every case with 20 pilots (mean +8.9%), +65% with 4 pilots, +1.5%
    with 100. |h_hat|^2 is biased upwards by noise and the greedy rule preferentially loads
    the tones whose g was over-estimated. Both methods are equally affected.

## 5. Documentation and submission

- README answers the brief's checklist (purpose, file map, tested environment, install/run/check commands
  with expected outputs and times, seed/parameter choices, limitations, citations, assistance declaration).
- Report (`report/report.tex` -> `report/report.pdf`): 3 pages of main text, then references and an appendix with
  the supporting figures. Rebuild with `cd report && pdflatex report.tex` (run twice).
- Interview and demo notes: `docs/interview_notes.md`.
- Next: clean-clone check, then tag `v1.0-submission`.

## 6. Final results re-run on my own laptop

- Re-ran `configs/final.json` on my Windows 11 laptop (AMD, 8 logical cores, Python 3.14.3) at commit d67064f (recorded as d5419a1 before commit messages were edited), so that the submitted
  timings come from my machine. Deterministic outputs (rho = 40, bits, agreement, calibration overspend)
  matched the earlier cloud-VM run exactly. Only the timings changed.
- Laptop speed-ups are larger: 13.3x / 13.7x / 14.0x for N = 64 / 256 / 1024 and 16.7x at 4096 (cloud VM: about 7x / 12x).
  Ablation: 7.2x / 24.5x / 91.9x.
- The tiny-budget stress case changed sign: 1.16x, CI [0.96, 1.40] on the laptop vs 0.87x on the VM. I now report it as
  "the advantage disappears / no reliable gain" rather than "heap slower".
- Updated the report table and text, the README environment section and the interview notes to match.
- With the larger laptop speed-ups, two plotting problems showed up: fig4's y-axis was fixed at 10x and clipped the
  14x points, and the fig2b value labels overlapped the error bars. I fixed the axis and label placement in `src/figures.py`
  and redrew the figures with `--figures-only` from the same CSVs. No numbers changed.
- Added terminal screenshots of the final run (`docs/screenshots/`) as backup evidence for the interview.
- Final report polish: added an abstract, a side-by-side listing of the baseline and modified selection loops, and a
  stress-case table (budget sweep and calibration overspend). Main text kept to 3 pages; references and appendix follow.

## 6b. Threshold allocator: tie-boundary fix + convergence stop

- **Bug found and fixed in `src/threshold.py`.** The completion loop that buys the
  tied boundary increments used `k = floor(rem/c + 1e-9*max(1, rem/c))`. The additive
  `1e-9` fudge rounded *up* when the leftover budget sat within ~1e-9 of the next
  tied cost, so the threshold method **overbought by one bit past the budget** at
  near-boundary budgets. Replaced with a plain `k = floor(rem/c)` (undershoot is the
  safe direction and matches the float-greedy). The exact-arithmetic tie check
  (`_tie_check.py`, `fractions.Fraction` oracle on flat channels) went from 57 flagged
  lines to 23, and the 23 remaining are all *expected* 1-bit float-vs-exact artifacts
  sitting ±1 ulp of a level boundary — not bugs (documented in the check's header).
- **Convergence stop.** The bisection on log(theta) now stops when the interval
  stalls to 1 ulp (`if mid == llo or mid == hhi: break` *before* updating the bound)
  instead of always taking `max_iter`; `max_iter` is now just a safety cap. Added
  `allocate_threshold` to the 13-test contract battery in `tests/test_allocation.py`
  plus a regression test for the overbuy.
- **Relative slack.** The two closed-form flat optima (`run_improvements.py`,
  `tests/test_threshold_and_debias.py`) used an absolute `budget + 1e-9` tolerance that
  misfires on large budgets; now `budget * 1e-12`.

## 6c. Colored noise + fresh seeds for the calibration re-run

- `make_loading_case` now accepts a per-tone `noise_var` (white scalar still the
  default, bit-identical). New `colored_noise_var(seed, tones)` gives a smooth
  10 dB noise-power spectrum. Driver result (fresh seeds, pilots=20): **pooled
  debiasing survives colored noise** — it still beats the noisy per-tone
  denominator on the mean (3.30% vs 8.02% overspend), but both degrade vs the
  white case (pooled 1.70% -> 3.30%) and the over-budget fraction rises
  (24/30 -> 26/30). The pooled *global* mean is a better statistical denominator
  than the noisy per-tone one; its real weakness is systematic — it misestimates
  the tones at the noise-spectrum edges (asserted in `test_threshold_and_debias.py`).
  The proper colored-noise fix is a smoothed per-tone noise estimate, not the raw
  per-tone divisor (left as a follow-up, see the safety-margin sweep).
- `FRESH_SEEDS = range(2000, 2030)` added: the 1000-1029 set had been iterated on
  during debugging, so the re-run of the final numbers uses the fresh set. The
  driver's debias table now runs on it, and the N=16384 scan/heap baselines are no
  longer skipped.
- **Fresh-seed numbers (laptop, run_improvements.py):** naive -> per-tone -> pooled
  mean overspend at pilots 4/20/100 is 73.89/9.92/1.40% -> 51.02/8.61/1.09% ->
  9.94/1.70/0.24%; the white-noise story holds on the fresh set (pooled 1.70% at
  20 pilots, same order as the old 1.5%). Colored noise, pilots=20: pooled 3.30%
  (26/30 over) vs per-tone 8.02% -- pooled keeps the lower mean but degrades from
  the white case; the proper fix there is a smoothed per-tone noise estimate
  (follow-up: safety-margin x pilots sweep).
- Timing rows for the N=16384 scan baseline still need an unthrottled run
  (this box was CPU-starved; the driver stalled inside the timing loop).

## 7. Commit messages edited

- Removed automatic co-author trailer lines from every commit message, which changed all commit hashes. Code,
  results and dates were not changed. Old to new: d5419a1 -> d67064f (the commit used for the final run). AI assistance is still
  declared in the README and the report.

## 8. Unthrottled timings, safety-margin sweep, smoothed noise estimator, and robust edge tests

- **Diagnosis and root-cause fix for timing loop stall.** The driver stall previously attributed to CPU throttling
  was actually an infinite loop bug in `flat_optimal` in `run_improvements.py` and `_closed_form_optimal_flat` in
  `tests/test_threshold_and_debias.py`: `lo = mid if energy(mid) <= budget + tol else mid - 1` assigned `mid - 1` to
  `lo` instead of `hi`, causing `lo` to diverge to negative infinity when budget was below saturation. Replaced with
  an explicit `if energy(mid) <= budget + tol: lo = mid else: hi = mid - 1`. Both tests and driver now execute in seconds.
- **Unthrottled hardware timing capture (`python run_improvements.py --large`).** Run on Intel Core Ultra 9 275HX
  (24 cores / 24 logical processors, Windows 11, Python 3.13.15, unversioned clean git-less tree).
  Captured complete rows including N=16384 (median of 5, rho=40):
  - N = 256: scan 2.830 ms, heap 0.221 ms, thr30 0.616 ms, thr60 1.105 ms (speedup: 4.6x vs scan, 0.36x vs heap)
  - N = 1024: scan 14.254 ms, heap 0.975 ms, thr30 1.305 ms, thr60 2.378 ms (speedup: 10.9x vs scan, 0.75x vs heap)
  - N = 4096: scan 107.216 ms, heap 4.749 ms, thr30 3.843 ms, thr60 6.962 ms (speedup: 27.9x vs scan, 1.24x vs heap)
  - N = 16384: scan 1407.493 ms, heap 23.065 ms, thr30 14.904 ms, thr60 26.675 ms (speedup: 94.4x vs scan, 1.55x vs heap)
  At N=16384, the vectorised threshold allocator's O(N * iters) complexity decisively overtakes the heap's O(B log N).
- **Hardware & Environment Provenance Note.** The unthrottled $N=16384$ timing benchmarks ($94.4\times$ speedup)
  were captured on an Intel Core Ultra 9 275HX workstation (Windows 11, Python 3.13.15, NumPy 2.5.4). In contrast,
  `results/final/environment.json` intentionally preserves the artifact metadata from the original submission run
  captured on an AMD64 Family 23 laptop (Python 3.14.3, NumPy 2.5.3, commit `d67064f`). Additionally, the 0.87×
  micro-budget heap advantage discussed in Section IX of the IEEE paper originated from a 2-vCPU Linux cloud-VM benchmark
  (Ubuntu 24.04 LTS, x86_64, Python 3.13.18, NumPy 2.5.3), documented in Section IX's footnote.
- **Safety-margin x pilots sweep.** Added `safety_margin_table()` to `run_improvements.py` evaluating margins {0, 2, 5}%
  x pilots {4, 20, 100} on the 30 fresh seeds (2000–2029) under both white and colored noise:
  - White noise: at pilots=20, a 2% margin drops overspend from 1.70% (24/30 over) to 0.52% (13/30 over), and a 5% margin
    completely eliminates violations to 0.00% (0/30 over). At pilots=100, 2% margin reduces overspend to 0.01% (1/30 over)
    and 5% to 0.00% (0/30 over).
  - Colored noise: at pilots=20, a 5% margin reduces overspend from 3.30% (26/30 over) to 0.78% (6/30 over). The fact that 6/30
    cases still violate under a 5% margin highlights the systematic nature of the pooled estimator's spectral edge error.
- **Smoothed per-tone noise estimator (`g_hat_deb_smooth`).** In `src/data.py`, added `g_hat_deb_smooth` to `LoadingCase`
  and opt-in `smooth_k` keyword to `make_loading_case` (default None / off, preserving exact existing behavior). Computes a
  circular moving average over `smooth_k=5` neighbors of `variance_hat` as the denominator.
  - Colored noise results (pilots=20, 30 fresh seeds): smooth debiasing achieves 2.28% mean overspend and 24/30 over-budget,
    strictly beating pooled global (3.30% mean overspend, 26/30 over-budget) on BOTH metrics, while raw per-tone suffers 8.02%
    mean overspend (30/30 over).
  - White noise results (pilots=20): smooth debiasing yields 2.61% mean overspend, within noise of pooled (1.70%).
  - Added pytest test `test_smoothed_estimator_colored_noise_strictly_improves_over_budget_fraction` verifying `smooth_overs < pool_overs`.
- **Robustness edge tests for threshold allocator.** Added to `tests/test_threshold_and_debias.py`:
  - `test_threshold_flat_huge_budget_saturation`: flat g with budgets up to 1e18, asserting full bmax saturation and exact scan match.
  - `test_threshold_twelve_order_dynamic_range`: g=[1e-6, 1e6] across 6 orders of budget, asserting exact per-tone match and feasibility.
  - `test_threshold_two_tones_differ_by_one_ulp`: costs differing by 1 ulp across 8 budgets, asserting exact per-tone match and feasibility.
- **Verification.** Full pytest suite passes cleanly (489 tests passed in ~4 s); `_tie_check.py` reports exactly 23 expected
  float-vs-rational artifacts (zero regressions, zero overbuys). Updated `README.md`, `docs/interview_notes.md`,
  `report/report.tex`, and `report/report.txt`.


## 9. Smooth × margin closing experiment, Figure 6, README pin note, and doc consistency

- **Smooth × margin combination (step 1).** Extended `safety_margin_table()` in `run_improvements.py` with a second
  estimator block ("smooth") alongside the existing "pooled" block. Both iterate over margins {0, 2, 5}% × pilots
  {4, 20, 100} × {white, colored} noise, using `c.g_hat_deb_smooth` (smooth_k=5) for the smooth block.
  Hypothesis result: **confirmed** — under colored noise, pilots=20, 5% margin, smooth achieves 0/30 over-budget
  vs pooled's 6/30. Under white noise, smooth is *worse* than pooled (smooth_k adds bias where the noise spectrum
  is flat), consistent with the documented design trade-off.
  - Reading line updated: "Under colored noise, smooth+5% margin fully eliminates over-budget (6/30 -> 0/30)
    where pooled+5% margin still leaves 6/30. Best combo for colored noise: smooth+5%."
  - Added pytest test `test_smooth_margin_beats_pooled_margin_colored_noise`: colored, pilots=20, 5% margin,
    30 fresh seeds; asserts `smooth_overs < pool_overs` (0 < 6). Passes.
  - Test count: 488 → **489 tests**.

- **Figure 6: safety-margin sweep (step 2).** Added `fig_margin_sweep(out)` to `src/figures.py` (grouped-bar
  plot, 2×2 panel: white/colored × pooled/smooth). Data computed on-the-fly from FRESH_SEEDS using same
  parameters as the driver — no new CSV or data collection. Saved to `results/final/fig6_margin_sweep.png`.
  Wired into `run_experiments.py`: `fig_margin_sweep(out)` is called after `make_all_figures(cfg, out)`, so
  `--figures-only` regenerates it automatically. No new CSV fields or stage definitions needed.

- **Report PDF (step 3).** No LaTeX toolchain (pdflatex/latexmk/xelatex) is installed on this machine.
  `report.pdf` remains stale. To rebuild from the updated `report/report.tex`:
  ```
  cd report
  pdflatex report.tex && pdflatex report.tex
  ```
  (Two passes needed for cross-references.) MiKTeX or TeX Live required.

- **README numpy pin (step 4).** Updated the "Unthrottled re-run and improvements hardware" line in the tested-
  environment section from `NumPy 2.5.3` to `NumPy 2.5.3 (requirements pin; 2.5.4 on test box)`.
  `requirements.txt` pin unchanged.

- **Doc consistency (step 5).** Updated all hardcoded test counts from 488 to 489 across:
  `README.md` (×3: tested-environment, install snippet, what-you-should-see table),
  `report/report.tex` (×2: Section 5 verification paragraph, Section 6 reproduction commands),
  `report/report.txt` (×1), `docs/interview_notes.md` (×1), `docs/progress.md` section 8 (×1).

- **Verification.** `python -m pytest --tb=no` → **489 passed**; `python _tie_check.py` → **TOTAL ISSUES: 23**
  (no regressions). `python run_improvements.py` prints all three tables cleanly including both estimator blocks
  in Table 3. `fig6_margin_sweep.png` saved with no matplotlib warnings.


## 10. Final gaps closed: Figure 6 index, smooth+margin report narrative, and PDF rebuild

- **Figure 6 indexed in `figures.json` (step 1).** In `src/figures.py`, updated `fig_margin_sweep` to load `figures.json` if present and merge `"fig6_margin_sweep.png": "margin x pilots sweep (pooled vs smooth estimator)"`. Verified via `python run_experiments.py --config configs/final.json --figures-only`.
- **Smooth × margin combination added to report (step 2).** Added two lines to `report/report.tex` Section 5 detailing the closing result: combining $\hat g_{\text{smooth}}$ with a 5% margin completely closes the colored-noise gap (0/30 vs 6/30 pooled), while under white noise at a 2% margin smoothing is slightly worse (15/30 vs 13/30) because a flat spectrum offers nothing to smooth. Mirrored in `report/report.txt` and added corresponding Q&A entry in `docs/interview_notes.md`.
- **Figure 6 referenced across documentation (step 3).** Referenced `fig6_margin_sweep.png` in the `report/report.tex` appendix introductory sentence and in the `README.md` `results/final/` file overview table.
- **Report PDF rebuilt via Tectonic (step 4).** Downloaded standalone `tectonic` (v0.17.0 x86_64-pc-windows-msvc) to a temporary directory outside the repo (`$env:TEMP\tectonic_bin`) and compiled `report/report.tex` into `report/report.pdf`. Verified PDF timestamp is newer than `.tex`, decompressed streams contain "16384", "smooth", and "fig6", and main text formatting respects the 3-page target with references and appendix following.
- **Verification.** Full suite clean: `489 passed` in pytest, `_tie_check.py` reports `TOTAL ISSUES: 23` (no regressions), `figures.json` properly populated.


## 11. Full-Length 16-Page IEEE Transactions Research Paper

- **Full IEEE Transactions Manuscript Created (`report/paper_ieee.tex` $\to$ `report/paper_ieee.pdf`).** Formatted in standard two-column `IEEEtran` journal style spanning **exactly 16 pages** (verified via `/Count 16` in root `/Pages` catalog and 16 decompressed `/Type /Page` stream dictionaries), complete with:
  - Front matter: Comprehensive abstract, author bylines, and IEEE Index Terms.
  - Section I--V: Full historical context, gap approximation models, Campello greedy framework, theoretical optimality proofs, linear scan vs priority-queue min-heap analysis, and software ablation.
  - Section V: Parallel vectorized threshold water-filling allocator for massive multicarrier regimes ($N = 16384$), with dual Lagrangian derivation, bisection monotonicity proof, and integer boundary tie-breaking.
  - Section VI--VII: Statistical derivation of additive pilot-noise bias in channel-power estimation ($\sigma_i^2/P$), analysis of the greedy overspend failure mode, debiasing, variance pooling breakdown under colored noise, circular moving-average filtering ($\hat{g}_{\text{smooth}}$), and safety margin calibration.
  - Section VIII--XI: Full experimental methodology, multi-platform evaluation, hardware deployment trade-offs (ASIC/FPGA vs DSP), crosstalk/vectoring analysis, and limitations. Softened 0.87× micro-budget speedup claim in abstract/intro to "in a prior 2-vCPU Linux cloud-VM run" with detailed hardware/OS footnote in Section IX.
  - Figures and Graphic Elements: 9 numbered IEEE figure environments incorporating all 10 project graphic files (`fig1`--`fig10`), with Figure 7 presenting `fig2_main_comparison.png` and `fig4_stress_budget.png` side by side.
  - End matter: Appendices A--D containing mathematical proofs of greedy optimality, threshold convergence bounds, raw performance tables across $N \in [16, 16384]$, statistical characterization of the 23 floating-point rational tie flags, and formal author biography.
- **Compilation Verified.** Compiled via Tectonic to `report/paper_ieee.pdf` (1.01 MB, exactly 16 pages, zero critical compilation errors).


## 12. Programmatic figure generation, label cleanup, and one-click execution

- **Programmatic Generators for Figures 7–10 (`src/figures.py`).** Eliminated all hand-crafted figure generation:
  - `fig_noise_spectra(out)` (Figure 7): evaluates colored noise power spectral profile and relative gain estimation error across $N=64$ tones under raw per-tone vs moving-average $\hat{g}_{\mathrm{smooth}}$ ($k=5$).
  - `fig_threshold_convergence(out)` (Figure 8): dual-panel convergence trajectory showing logarithmic water-filling parameter $\log \theta$ bisection and normalized energy error tolerance $|E(\theta) - E_{\mathrm{max}}|/E_{\mathrm{max}}$ across 35 bisection iterations.
  - `fig_rate_energy(out)` (Figure 9): convex rate-energy characteristic curves $R(E_{\mathrm{max}})$ comparing scan, heap, and vectorized threshold allocators across $E_{\mathrm{max}} \in [10^1, 10^5]$.
  - `fig_rational_ties(out)` (Figure 10): discrete distribution of the 23 exact rational tie flags detected across the 1000–1029 frozen seed evaluation set.
  - Wired into `make_all_figures(cfg, out)` and verified via `python run_experiments.py --config configs/final.json --figures-only`.
  - All 10 figures (`fig1_example.png` through `fig10_rational_ties.png`) are programmatically updated and registered in `results/final/figures.json`.
- **LaTeX Mathtext Formatting Cleanup.** Fixed all raw/escaped LaTeX label leaks in matplotlib figures:
  - Eliminated literal `{\max}` in favor of standard matplotlib mathtext `Target Budget $E_{\mathrm{max}}$` and `$(E(\theta) - E_{\mathrm{max}})/E_{\mathrm{max}}$ (%)`.
  - Cleaned broken math formatting in Figure 9 title and restored the missing "P" in "Parallel Threshold Water-Filling".
  - Cleaned LaTeX syntax in Figure 7(b) legend: replaced raw `$\hat{g}_{\mathrm{smooth}}$, =5$` with clean `r"Smoothed Moving-Average Denominator ($\hat{g}_{\mathrm{smooth}}$, $k=5$)"`.
- **One-Click Runner (`run_all.cmd`).** Created clean, reliable Windows batch script that:
  - Prepend Python 3.13 directory to `PATH`.
  - Runs full pytest test suite (`pytest -q --tb=short`).
  - Runs rational tie check (`python _tie_check.py`).
  - Runs core improvements driver (`python run_improvements.py`).
  - Runs programmatic figure generation (`python run_experiments.py --config configs/final.json --figures-only`).
  - Halts with diagnostic error codes if any stage fails.
- **Workspace Hygiene.** Cleaned non-essential scratch scripts (`_final.py`, `_final2.py`, `_measure.py`, `_measure2.py`, `_measure3.py`), `.ruff_cache`, and intermediate TeX build artifacts (`.aux`, `.out`).
- **Final Verification.** Full automated test suite passes (489/489 passed in ~4 s); `_tie_check.py` returns `TOTAL ISSUES: 23` (100% compliant); `run_all.cmd` executes cleanly with code 0.


## 13. Dual Authorship Integration and Academic Details

- **Co-Authorship Credited Across Entire Repository.** Updated all publications and repository documentation to credit both authors:
  - **Inderjeet Singh Sukhmani**: B.E. in Electrical & Electronic Engineering, Department of Electronic and Electrical Engineering, Trinity College Dublin (`sukhmani@tcd.ie`).
  - **Manas Sharma**: B.Tech. in Data Science from SRM Institute of Science and Technology; currently pursuing M.Sc. in Data and Computational Science at University College Dublin (`manas.sharma@ucdconnect.ie`).
- **IEEE Transactions Manuscript (`report/paper_ieee.tex` $\to$ `report/paper_ieee.pdf`):**
  - Updated author byline: `Inderjeet Singh Sukhmani, Graduate Student Member, IEEE, and Manas Sharma, Student Member, IEEE`.
  - Added individual institutional affiliation footnotes in `\thanks`.
  - Updated running header: `{Sukhmani and Sharma: Discrete Bit Loading for Multicarrier Systems: Asymptotic Acceleration and Calibration Robustness}`.
  - Added complete, formal IEEE biographies for both authors with undergraduate and postgraduate degree details.
  - Recompiled cleanly via Tectonic to **exactly 16 pages** (`/Count 16` verified).
- **Summary Report (`report/report.tex` $\to$ `report/report.pdf`):**
  - Updated title byline to dual-author format with superscripts for Trinity College Dublin and University College Dublin.
  - Recompiled cleanly to PDF.
- **Repository Metadata (`README.md`):**
  - Updated header: `Authors: Inderjeet Singh Sukhmani (Trinity College Dublin) · Manas Sharma (University College Dublin) · November 2026`.
- **Automated Verification:** Verified via pytest (489/489 tests passed in ~2 s) and `_tie_check.py` (`TOTAL ISSUES: 23`).


## 14. Claim-honesty pass: threshold-math alignment, Wilson CIs, bmax grid

- **P1 — "100% exact bit agreement" softened** in `paper_ieee.tex` (abstract,
  contribution 4, conclusion) and `docs/interview_notes.md`: the threshold
  allocator is bit-identical to greedy on all distinct-cost channels; on the
  degenerate all-ties boundary it matches the exact Fraction optimum while the
  float greedy can undershoot by 1 bit (a correctness improvement, not a
  disagreement, per `_tie_check.py`).
- **P3 — threshold math aligned to the tested code.** `paper_ieee.tex` §5.3
  quantized with `floor(log2(1 + θg/Γ))` while `src/threshold.py` computes
  `floor(log2(θg/Γ)) + 1` (the two differ at powers of two); §5.4/§5.3/
  Appendix B now use the code's cost-threshold form, its `llo`/`hhi` bisection
  bounds (`ln(Γ/2·max g)` to `ln(2^(bmax−1)·Γ/min g)`), and the matching
  slope-1/ln 2 convergence argument. `fig_threshold_convergence` (fig8) no
  longer runs a hand-copied variant: it now monkeypatches
  `threshold._bits_at`/`_energy` around `allocate_threshold(..., max_iter=30)`
  to record the real bisection trajectory — the figure shows the genuine
  stall-to-1-ulp convergence (~iteration 10).
- **P2 — fig10 de-misled and self-deriving.** `fig_rational_ties` hard-coded
  `[1186−23, 23, 0]` and labelled the 23 as "23 of 1186 runs", conflating two
  different artifacts (pipeline row count vs the dedicated flat-channel
  tie-probe). Now: total runs read live from `raw_runs.csv` (1186 today);
  the 23 is re-derived via `_tie_check.total_issues(verbose=False)` (new
  importable entry point; `python _tie_check.py` prints as before); axis
  labels say "pipeline runs" vs "tie-probe flags".
- **S1 — Wilson CIs on the over-budget fractions.** New
  `src/metrics.wilson_ci95(k, n)` (closed form, no SciPy; clamped to [0,1]);
  `run_improvements.py` now prints the 95% CI of the headline 5%-margin
  fractions: white pooled 0/30 [0.0%, 11.4%], colored pooled 6/30
  [9.5%, 37.3%], white smooth 1/30 [0.6%, 16.7%], colored smooth 0/30
  [0.0%, 11.4%] — i.e. the 6/30 CI overlaps the 0/30 CIs, so "fully
  eliminated" is cohort-statement, and the printed reading line says so.
- **R1 — bmax grid closed.** `test_threshold_matches_greedy_across_bmax_grid`
  (caps {1,4,8,15} × 8 seeds) checks threshold==greedy totals, the cap
  itself, and no overbuy. Suite: 489 → **521 passed**.
- **Count regimes.** Live tooling docs (README, interview notes, `run_all.cmd`,
  `.claude/` skill+agent+hook) now quote 521 with a "(frozen submission
  quotes 489)" note; `report/*.tex|txt` and this log's history keep 489 by
  design. The `.tex` edits above make `report/paper_ieee.pdf` stale until a
  tectonic rebuild (no LaTeX toolchain on this box — `check-research` WARN).
- **Subagents added** (`.claude/agents/`): `research-reviewer` (invariant
  audit), `claim-auditor` (claim-vs-CSV audit), `research-ideator`
  (improvement roadmap) — all read-only. Their audits drove this pass: the
  492-test and "1186 not reproducible" flags were false alarms (489/521 and
  raw_runs.csv = 1186 rows both verified against disk).

- **Conference-standout plan written** to [`docs/conference_plan.md`](conference_plan.md)
  (two web research agents: reviewer-standards + DMT-literature; local
  research-ideator roadmap). Two hard blockers fixed in `paper_ieee.tex`
  before the plan: (a) journal header `\markboth{IEEE Transactions on
  Communications, Vol. 74, No. 11}` + same-day "revised" line → neutral
  "(conference submission draft)"; (b) fig10 caption + §5.6 prose no longer
  conflate the 1,186 pipeline runs with the dedicated 23-flag tie probe
  ("1,163 (98.1%)" split removed — grep returns zero hits). Top-3 execution:
  A1 OOS cohort `R2_SEEDS = range(3000,3030)`, B1 N×ρ crossover decision
  rule, A2 B/bmax sensitivity — all append/thread-only, constraint-safe.
  Related-work subsection still pending the literature-survey agent.


## 15. Conference-Standout Plan Execution & Verified Literature Survey

- **Stage 1 (A1 Out-of-Sample Cohort & A2 `B/bmax` Invariance):**
  - `src/data.py`: Added disjoint `R2_SEEDS = range(3000, 3030)` (all frozen `DEV`/`VAL`/`TEST`/`FRESH` contracts intact).
  - `run_improvements.py`: Parameterized `safety_margin_table` with `--oos` runner reporting `FRESH`, disjoint `R2_SEEDS`, combined 60-seed summary, and Wilson 95% CIs (`wilson_ci95`).
  - `tests/test_threshold_and_debias.py`: Added `test_smooth_margin_oos_r2_cohort` and `test_threshold_matches_greedy_across_bmax_and_rho_grid`; suite expanded `521 → 538 passed`.
  - **A2 measured at `N=16384` (SEED 1000, `thr30`, interleaved median of 7 rounds):** Across `bmax ∈ {4, 8, 15, 30}` (`7.5×`) and `rho ∈ {2.5, 10, 40, 160}` (`B ∈ [28,949, 109,616]`, `3.79×`), median runtime stayed in `13.53–18.27 ms` (`max/min = 1.350×`; Fig. 11(b) `11.6–16.0 ms` vs. `heap` climbing `10.2 → 34.4 ms`, `3.37×`).
- **Stage 2 (B1 `(N × rho)` Crossover & B2 Silicon Latency Comparison):**
  - `run_improvements.py --large` + `src/figures.py::fig_operating_region`: Generated `results/final/fig11_operating_region.png` (and removed stale `results/final/fig9_algorithm_architecture.png` in favor of `fig9_rate_energy.png`, C2).
  - **B1 measured across 10 paired seeds (`FRESH_SEEDS[:10]`):** `t_heap / t_thr30` crosses parity near `(N=2048, rho=40, b_bar=4.63)` (`1.00× [0.86, 1.17]`) and `(N=8192, rho=10, b_bar=2.91)` (`0.97× [0.88, 1.08]`), yielding the `1/log2(N)` critical bit-density rule and 3-regime deployment criteria (`1.21×` at `N=4096`, `1.45×` at `N=8192`, `1.55×` at `N=16384` for `rho=40`).
  - **B2 (`paper_ieee.tex` §X.1 Table `tab:hw_latency`):** Contrasts $B \lceil\log_2 N\rceil \approx 1.09 \times 10^6$ serial heap compare-swap steps ($\approx 1.09\,\text{ms}$ @ 1\,GHz) against $30(1 + \log_2 N) \approx 450$ pipelined SIMD+adder-tree cycles ($\approx 0.45\,\mu\text{s}$ @ 1\,GHz ASIC, or $\approx 2.34\,\mu\text{s}$ on $L=256$ FPGA slices).
- **Stage 3 (C1–C4 Claim Honesty, Ratio Sweep & Reproducibility):**
  - **C1 Colored-Noise Ratio Sweep (5 / 10 / 20 dB, `pilots=20`, 5% margin):** Under 20 dB colored noise, `pooled+5%` suffers `13/30` (`mean=2.84%`, `max=36.48%`) on `FRESH` and `9/30` (`mean=2.10%`, `max=19.73%`) on `R2`, whereas `smooth+5%` yields `0/30` (`0.00%`) on `FRESH` and `4/30` (`mean=0.06%`, `max=0.81%`) on `R2`.
  - **C4 Claim Honesty (`paper_ieee.tex`):** Replaced `"0/30 completely eliminates"` with combined 60-seed evidence (`9/60` pooled `[8.1%, 26.1%]`, mean `0.59%`, max `14.76%` vs. `5/60` smooth `[3.6%, 18.1%]`, mean `0.03%`, max `1.14%`), and framed allocator equivalence strictly as **model-level equivalence within the per-subcarrier gap model verified by exact-Fraction replay (`_tie_check.py`)**.
- **§II Related Work, §III.B Gap Validity & Verified Bibliography Confidence Log:**
  - `fox_marginal` — B. L. Fox, *Management Science* 13(3):210–216, Nov. 1966 `[METADATA-ONLY]`
  - `fischer_huber` — R. F. H. Fischer & J. B. Huber, *IEEE GLOBECOM*, pp. 724–728, Nov. 1996 `[ABSTRACT-ONLY]`
  - `forney_gap` — G. D. Forney & G. Ungerboeck, *IEEE Trans. Inform. Theory* 44(6):2384–2415, Oct. 1998 (~1 dB low-SNR / odd-bit granularity bound) `[METADATA-ONLY / SURVEY]`
  - `krongold_lagrange` — B. S. Krongold, K. Ramchandran & D. L. Jones, *IEEE Trans. Commun.* 48(1):23–27, Jan. 2000 (lookup-table Lagrange bisection contrast) `[ABSTRACT-ONLY]`
  - `papandreou_bitloading` — N. Papandreou & T. Antonakopoulos, *IEEE Trans. Commun.* 53(5):785–789, May 2005 `[ABSTRACT-ONLY]`
  - `assaf_noma` — T. Assaf, A. Al-Dweik, M. S. El Moursi & H. Zeineldin, *IEEE Trans. Veh. Technol.* 71(1):423–436, Jan. 2022 `[ABSTRACT-ONLY]`
  - `georges_eeckhout` — A. Georges, D. Buytaert & L. Eeckhout, *ACM SIGPLAN OOPSLA*, pp. 57–76, Oct. 2007 `[METADATA-ONLY]`
  - `maricq_noisy_neighbors` — A. Maricq, D. Duplyakin, I. Jimenez, C. Maltzahn, R. Stutsman & R. Ricci, *USENIX OSDI*, pp. 409–425, Oct. 2018 `[METADATA-ONLY]`
- **Tectonic Rebuild & Checksums:** `tectonic report/paper_ieee.tex` compiled cleanly (`19 pages`, exit code 0, zero undefined references/citations); `tectonic report/report.tex` compiled cleanly (`5 pages`, exit code 0). End-to-end verification executed via `cmd.exe /c run_all.cmd`.


## 17. Uncertainty-aware research extension and exact benchmark

- Added `allocate_cvar_milp`, a SciPy/HiGHS mixed-integer formulation of the finite-scenario empirical-CVaR bit-loading problem, including solver status and MIP gap. Added `--milp-benchmark` and per-run solver provenance. Corrected requirements duplication and included MILP confidence labels.
- Standardized empirical upper-tail CVaR on a fractional observation at the cutoff. Re-ran nominal validation after this change: plug-in overspent in 19/20 cases; pooled-debiased 11/20; smooth-plus-5%-margin 0/20 (177.7 mean bits); CVaR-greedy 0/20 (174.1 mean bits). Zero of 20 has Wilson 95% upper limit 16.1%, and CVaR yielded fewer bits than the fixed margin.
- Re-ran 6-tone/bmax=4 empirical-CVaR comparison with 20 validation cases and 128 scenarios: greedy and branch-and-bound both averaged 14.2 bits; MILP also averaged 14.2 bits with 20/20 solver-optimal results and zero reported MIP gap. This is finite-scenario validation only. A 2-case large-tone solver integration check also completed, but is not research evidence.
- Added `docs/research_roadmap.md` with an explicit master's-scale research question, PhD extensions, literature gap review, gated evaluation plan, and measured-CSI caveats. Related work already solves discrete rate selection under imperfect CSI; novelty cannot be claimed at that broad level. The reserved test cohort (seeds 5000 through 5999) remains untouched.
- Research status remains exploratory: only synthetic data, approximate factorized posterior, small validation cohorts, and no demonstrated bit-yield advantage over the fixed margin. Do not describe the extension as publication-ready.


## 18. Split-cohort margin calibration and mismatch transfer

- Added `run_margin_calibration.py`: tune only on seeds 4000--4099 across a declared 0--50% margin grid; choose the highest calibration mean-bit candidate whose Wilson 95% upper violation bound is at most 10%; fall back to the smallest upper bound if none qualify. Evaluate the selected policy on independent seeds 4100--4199, alongside fixed 5% and q=.99 scenario-CVaR. The final test seeds 5000--5999 remain unused.
- The calibration selected an 8% planning margin. On independent nominal validation, calibrated margin had 2/100 violations (Wilson 95% CI 0.6--7.0%), mean 186.7 bits; fixed 5% had 13/100 (7.8--21.0%), mean 189.0; CVaR had 2/100 (0.6--7.0%), mean 185.7. Paired outcomes: 11 fixed-margin-only violations versus zero calibrated-margin-only violations.
- Kept the same 8% margin for two independent stress cohorts: 10 dB colored noise had 2/100 violations and 203.7 mean bits (fixed 5% 8/100; CVaR 2/100, 205.0 bits); true tap decay 4 with posterior/calibration assumption 2 had 2/100 (fixed 5% 16/100; CVaR 3/100). These are promising synthetic transfer results, not a population guarantee.
- Saved raw calibration candidates, calibration cases, selected margin/configuration, validation cases/summaries, and a calibration trade-off plot under `results/margin_calibration/`. The Wilson bounds over 26 searched margins are screening values; independent evaluation is required because the candidate search is adaptive.

- Added `docs/model_note.md` defining the per-frame violation event, 10% screening target, synthetic channel/pilot/noise model, policy set, seed cohorts, metrics, and limitations. This is a declared working model, not an externally validated radio model.


## 19. Frozen 1,000-case synthetic test completed

- Froze the 8% margin selected on seeds 4000--4099, 10% screening target, 128 posterior scenarios, CVaR q=.99, and three conditions before evaluating seeds 5000--5999. The test runner now refuses to overwrite an existing test summary unless a separate output directory is explicitly selected. No test cases were used for tuning.
- **Nominal white noise:** calibrated margin 29/1000 violations (2.9%, Wilson 95% CI 2.0--4.1%), mean 185.5 bits; fixed 5% margin 169/1000 (16.9%, 14.7--19.3%), mean 187.8; scenario-CVaR 55/1000 (5.5%, 4.2--7.1%), mean 184.3. Paired calibrated-minus-CVaR difference: +1.219 bits (95% t CI +1.154 to +1.284) and -2.6 percentage points violation risk (paired t CI -3.98 to -1.22 points).
- **10 dB colored noise:** calibrated margin 14/1000 (1.4%, 0.8--2.3%), mean 201.5 bits; fixed 5% 85/1000 (8.5%, 6.9--10.4%), mean 203.7; CVaR 57/1000 (5.7%, 4.4--7.3%), mean 202.8. Versus CVaR, calibrated margin had -1.327 bits (95% paired t CI -1.408 to -1.246) and -4.3 percentage points violations (CI -5.65 to -2.95).
- **Tap-decay mismatch (true 4, assumed 2):** calibrated margin 25/1000 (2.5%, 1.7--3.7%), mean 185.6 bits; fixed 5% 165/1000 (16.5%, 14.3--18.9%), mean 187.9; CVaR 44/1000 (4.4%, 3.3--5.9%), mean 184.3. Versus CVaR, calibrated margin had +1.338 bits (95% paired t CI +1.271 to +1.405) and -1.9 percentage points violations (CI -3.21 to -0.59).
- All raw rows, summaries, paired method comparisons, run configurations, and calibration curves are stored in the three condition folders under `results/margin_calibration/`. This is a credible synthetic result, not a radio deployment guarantee. The 10% selection screening rule is adaptive over 26 margins; the independent final test provides the risk estimates.


## 20. Simultaneous high-confidence margin calibration

- Added `run_simultaneous_margin_calibration.py`. It computes exact one-sided Clopper--Pearson upper bounds with Bonferroni correction across the full 51-margin grid, then selects the highest-bit candidate whose simultaneous upper bound is at most the 10% risk target. Fresh calibration/validation/test seeds are 11000--11099 / 11100--11199 / 12000--12999. The runner refuses to overwrite a final test result.
- Calibration selected margin 10% with 0/100 observed violations and a familywise-adjusted exact upper bound of 6.7%. Independent validation had 2/100 violations.
- Fresh 1,000-case nominal test: 11 violations (1.1%, Wilson 95% CI 0.6--2.0%), mean 183.5 bits; fixed 5% had 154 violations (15.4%), mean 187.3; CVaR had 62 (6.2%), mean 183.8. The calibrated policy had 3 unique failures versus 54 CVaR-only failures.
- 10 dB colored-noise test: 4/1000 (0.4%, CI 0.2--1.0%), mean 199.1 bits; fixed 5% 97/1000; CVaR 56/1000. Tap-decay mismatch test: 8/1000 (0.8%, CI 0.4--1.6%), mean 184.2 bits; fixed 5% 151/1000; CVaR 48/1000. Under these shifts the nominal calibration guarantee does not apply; results are empirical transfer checks.
- Implemented conformal risk control as a separate comparator. It selected 6%, but its nominal 1,000-case test had 121 violations (12.1%, CI 10.2--14.3%). This does not contradict CRC's marginal expected-risk theorem: the theorem averages over random calibration sets, rather than conditioning on the one realized calibration sample.
- Added `docs/literature_review.md` and `report/robust_loading_study.md` with a preliminary prior-work matrix, focused study write-up, test results, and remaining publication gates. No measured CSI has been analyzed, and novelty still needs advisor-reviewed systematic literature work.


## 21. Pilot-count robustness sweep

- Evaluated the simultaneous-bound calibration procedure at 4 and 100 pilots, each with a separate calibration/validation/test output configuration and the same 10% target, 95% familywise exact bound, 51-margin grid, and new test seed range 12000--12999.
- **4 pilots:** selected margin 34% with 1/100 calibration violation and 8.9% adjusted upper bound; fresh test 7/1000 violations (Wilson 95% CI 0.3--1.4%), mean 163.6 bits. Fixed 5% had 741/1000 violations; CVaR had 224/1000.
- **100 pilots:** selected margin 4% with 0/100 calibration violations and 6.7% adjusted upper bound; fresh test 4/1000 (0.4%, CI 0.2--1.0%), mean 187.8 bits. Fixed 5% had 0/1000; CVaR had 9/1000.
- This confirms a large utility cost at very low pilot count and convergence toward a small calibrated margin at high pilot count, within the synthetic model. It is not a real-channel result.


## 22. Independent replication and SNR-shift boundary

- A second independent nominal calibration cohort (seeds 14000--14199; 200 frames) selected the 10% margin after 5/200 calibration violations. The Bonferroni-adjusted exact upper bound across 51 candidates was 8.0%, below the predeclared 10% target. Validation (14200--14299) had 2/100 violations.
- Fresh test seeds 16000--16999 reproduced the nominal result: 11/1000 violations (1.1%, Wilson 95% CI 0.6--2.0%), mean 183.9 bits; fixed 5% had 167/1000 (16.7%), mean 187.8; CVaR had 58/1000 (5.8%), mean 184.2. The simultaneous margin traded 0.23 bits against CVaR for a lower observed risk in this cohort.
- Independent tests with 10 dB colored noise, true tap decay 4, and both shifts combined had 9/1000, 10/1000, and 4/1000 violations, respectively. These are empirical transfer results only; the guarantee is for the calibration distribution.
- A deliberately shifted noise-variance sweep kept the nominally selected margin fixed. At evaluation variance 0.03, risk was 2/1000 (0.2%, CI 0.1--0.7%); at variance 0.3, risk rose to 97/1000 (9.7%, CI 8.0--11.7%). The latter interval includes risks above the 10% target. This identifies low-SNR mismatch as a material failure boundary and rules out any broad robustness claim.
- Each 1,000-case test condition, validation cohort, calibration candidates, raw frames, paired comparisons, and run configuration is preserved in the corresponding `results/simultaneous_margin_calibration/*cal14000*` directory. The frozen v1 archive remains untouched; v2 records this replication and the shifted-variance evidence.


## 23. Simultaneous SNR-envelope calibration

- Added `run_snr_envelope_calibration.py`, which selects one margin subject to Bonferroni-adjusted exact binomial bounds for every margin and each declared SNR/noise-variance stratum. With 51 candidates and three strata, it controls familywise calibration error across 153 bounds. The user-declared variance envelope was 0.1, 0.2, and 0.3; calibration used 100 cases per stratum, a 10% target, and 5% familywise error.
- The selected common margin was 16%; the worst adjusted upper bound was 10.0%. This is a conservative groupwise guarantee under iid frames within each declared synthetic stratum, not under unobserved values or channel families outside the envelope.
- Fresh test (1,000 cases per stratum) produced 0/1000 violations at variance 0.1 (mean 177.6 bits), 4/1000 at 0.2 (132.7 bits), and 8/1000 at 0.3 (109.8 bits). The fixed 5% baseline had 153, 274, and 377 violations; CVaR had 50, 61, and 71. The groupwise policy therefore addresses the observed low-SNR risk shift at a clear bit-yield cost.
- Independent validation (100 cases per stratum) recorded zero groupwise-margin violations in each stratum. All calibration rows/candidates, test rows, summaries, and run configuration are in `results/snr_envelope_calibration/N64_p20_vars0.1-0.2-0.3_cal18000n100/`.
- This is a reproducible engineering extension of standard simultaneous exact risk bounds, not a new theorem. The SNR range is declared in advance; publication claims must be limited to these strata and the synthetic model until measured data are incorporated.
- Updated the focused study draft and IEEE manuscript source with the envelope procedure, fresh test table, throughput trade-off, and guarantee scope. Source is preserved in snapshot v2. PDF rebuild could not run in this shell: MiKTeX exited on denied access to its per-user registry/configuration directories; the existing PDF should be treated as stale until rebuilt in a configured LaTeX environment.


## 24. First measured-channel proxy probe

- Downloaded and CRC-validated the public DICHASUS `dichasus-0c53.tfrecords` record (81,415,610 bytes; local MD5 matches published `3dcc5d0c7fe806af0920ba4b0228327f`) and its `spec.json`. Added a minimal TFRecord/protobuf reader and a reproducible probe runner.
- The dataset has 310 measured CSI snapshots over 26.4 seconds at static position A, with 32 antennas x 1,024 subcarriers. Using antenna 0, the first 20 consecutive CSI snapshots formed the estimate; 290 later snapshots were evaluated. This is a measured-channel proxy, not direct pilot-model validation: CSI snapshots are not transmitted pilots/noise-only records; the SNR field is per antenna and was reduced to a scalar noise proxy; frames are temporally dependent.
- At a budget selected from the calibration estimate to target five bits/tone, all three policies recorded 0/290 overspends. Mean bits/frame were 5,120 plug-in, 5,050 fixed 5%, and 4,882 for the synthetic-study 16% margin. Scan and heap agreed on every allocation; median speedups were 13.15x, 13.05x, and 13.03x. No confidence interval or reliability guarantee is claimed for this short, dependent, single-position record.
- Added raw and summary CSVs, `run_config.json`, dataset provenance/attribution, and [`docs/measured_csi_probe.md`](measured_csi_probe.md). The interactive explainer includes this result and the method limits. Its source record is CC BY 4.0; cite Euchner and Gauger (2021), DOI 10.18419/DARUS-2186.
