# Discrete bit loading for DMT: linear scan vs priority queue

**EEP55C36 Computational Methods and Algorithms — final project, Track D (Data transmission).**
Authors: Inderjeet Singh Sukhmani (Trinity College Dublin) · Manas Sharma (University College Dublin) · November 2026

## What this project does

In discrete multitone (DMT) transmission, *bit loading* decides how many bits each tone carries under a
total energy budget. This repository:

1. **Reproduces** the discrete marginal-energy (greedy) allocation core of
   J. Campello, *"Practical Bit Loading for DMT"*, IEEE ICC 1999, DOI
   [10.1109/ICC.1999.765384](https://doi.org/10.1109/ICC.1999.765384). The **baseline** scans all tones
   with `numpy.argmin` for every one-bit increment.
2. **Changes one thing.** It selects the next increment from a **binary min-heap (priority queue)**
   instead. The allocation stays identical, but each step costs O(log N) instead of O(N).
3. **Compares** both methods fairly. It uses paired synthetic test cases at 3 problem sizes and 2 information
   conditions, plus stress cases, an ablation and 95% confidence intervals.

**Main finding.** The allocations are identical in 100% of 1186 runs. The heap is **13–14× faster** at
N = 64–1024 and **16.7× faster** at N = 4096. The advantage **disappears for tiny budgets**: at ρ = 0.01 the speed-up is
1.16×, 95% CI [0.96, 1.40]. The hypothesis "the speed-up grows with N" is only partly supported, because NumPy
vectorisation hides the O(N) scan cost until N ≈ 1000. Full write-up: [report/report.pdf](report/report.pdf).

Scope and simplifications: only the greedy core with a per-tone cap `bmax` is reproduced. The paper's
initialisation and acceleration steps are not. All data are **synthetic**, and no physical error-rate claims are made.

## Where things are

| What | Where |
|---|---|
| Baseline (scan) | [`src/baseline.py`](src/baseline.py), `allocate_scan` |
| Modification (heap) and ablation | [`src/modified.py`](src/modified.py), `allocate_heap`, `heap_setup`, `heap_allocate`, `allocate_list_scan` |
| Threshold allocator (parallel water-filling) | [`src/threshold.py`](src/threshold.py), `allocate_threshold` |
| Shared input checks and result type | [`src/common.py`](src/common.py) |
| Synthetic data generator and debiased estimators | [`src/data.py`](src/data.py), `make_loading_case`, `colored_noise_var` |
| Metrics and 95% CIs | [`src/metrics.py`](src/metrics.py) |
| Figures (drawn only from CSV) | [`src/figures.py`](src/figures.py) |
| Experiment pipeline | [`run_experiments.py`](run_experiments.py) |
| Improvements pipeline (debias, safety margin, threshold) | [`run_improvements.py`](run_improvements.py) |
| Posterior scenarios and risk-aware allocation | [`src/robust.py`](src/robust.py), [`run_robust_experiments.py`](run_robust_experiments.py) |
| Research protocol and uncertainty-model limits | [`docs/robust_loading.md`](docs/robust_loading.md) |
| One-click automated runner | [`run_all.cmd`](run_all.cmd) |
| Rational Fraction tie check | [`_tie_check.py`](_tie_check.py) |
| Experiment settings | [`configs/smoke.json`](configs/smoke.json), [`configs/final.json`](configs/final.json) |
| Checks | [`tests/`](tests) |
| Submitted results | [`results/final/`](results/final) (`summary.csv`, `raw_runs.csv`, `validation.csv`, `environment.json`, `fig1`–`fig11` PNGs, `figures.json`) |
| Report (PDF and LaTeX source) | [`report/report.pdf`](report/report.pdf), [`report/report.tex`](report/report.tex) |
| IEEE Full Paper (Transactions manuscript) | [`report/paper_ieee.pdf`](report/paper_ieee.pdf), [`report/paper_ieee.tex`](report/paper_ieee.tex) |
| Development log | [`docs/progress.md`](docs/progress.md) |
| Screenshots of the final run (backup evidence) | [`docs/screenshots/`](docs/screenshots) |
| Interview / demo notes | [`docs/interview_notes.md`](docs/interview_notes.md) |

## Tested environment

- **Submitted results:** Windows 11 laptop (build 26300), AMD x86-64 CPU (Family 23 Model 160, 8 logical cores),
  Python 3.14.3, run from the VS Code PowerShell terminal.
  The exact CPU, OS and versions are recorded in `results/final/environment.json`.
  Terminal screenshots of that run: [`docs/screenshots/`](docs/screenshots).
- **Unthrottled re-run and improvements hardware:** Windows 11, Intel Core Ultra 9 275HX CPU (24 cores / 24 logical processors, 2.7 GHz base),
  Python 3.13.15, NumPy 2.5.3 (requirements pin; 2.5.4 on test box), matplotlib 3.11.2, pytest 9.1.1 (538 tests passing, `_tie_check.py` 23 expected flags; the frozen 3-page submission quoted 489 at ship time).
  Git-less provenance: unversioned clean directory `eep55c36-bit-loading-main` branched from submitted commit `d67064f`.
  Unthrottled timing loop verified with full N=16384 row captured (`python run_improvements.py --large`).
- Also tested on Ubuntu 24.04 (x86_64, 2-vCPU cloud VM, Python 3.13.18). Identical allocations, smaller speed-ups (~7×).
- NumPy 2.5.3, matplotlib 3.11.2, pytest 9.1.1 (pinned in `requirements.txt`).
- No pandas or GPU needed. SciPy is used only by the optional MILP and simultaneous-confidence calibration tools. Any Python ≥ 3.10 with these packages should work. macOS was not tested, but no
  OS-specific code is used (only `pathlib` paths).

## Install, check and run

> **Public Reproducibility Artifacts:** This repository provides single-command seeded reproduction via `run_all.cmd` (or the step commands below) and exposes the exact-rational oracle (`fractions.Fraction`) replay suite `_tie_check.py` plus the full 538-test `pytest` contract as standalone public verification artifacts.

```bash
git clone https://github.com/ijsukhmani13-star/eep55c36-bit-loading.git
cd eep55c36-bit-loading
git checkout v1.0-submission
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# Option A: One-click runner (executes pytest, tie-check, improvements, and figure generation)
run_all.cmd                                               # Windows cmd / PowerShell

# Option B: Individual step commands
python -m pytest                                          # checks: 538 passed, ~3 s
python _tie_check.py                                      # exact-Fraction tie replay: 23 expected float artifacts
python run_improvements.py --large                        # debiasing, safety sweep, N=16384 + (N x rho) crossover & B/bmax grid
python run_improvements.py --oos                          # out-of-sample R2 cohort (3000-3029) + combined 60-seed Wilson CIs
python run_robust_experiments.py --cohort validation --cases 20  # risk-aware pilot-uncertainty evaluation
python run_robust_experiments.py --cohort validation --cases 20 --tones 6 --bmax 4 --exact-small-benchmark  # greedy vs exact CVaR
python run_robust_experiments.py --cohort validation --cases 20 --tones 6 --bmax 4 --exact-small-benchmark --milp-benchmark  # branch-and-bound vs MILP
python run_margin_calibration.py                      # tune on 4000-4099, evaluate on 4100-4199
python run_margin_calibration.py --validation-noise-color-db 10  # transfer to colored noise
python run_margin_calibration.py --validation-delay-decay 4       # transfer to channel mismatch
python run_crc_margin_calibration.py --cohort validation        # marginal conformal-risk-control comparison
python run_simultaneous_margin_calibration.py --cohort validation # exact, familywise risk screening
python run_simultaneous_margin_calibration.py --cohort test       # fresh final cohort (run once)
python run_snr_envelope_calibration.py --cohort validation       # shared margin across declared SNR/noise strata
python run_snr_envelope_calibration.py --cohort test              # fresh 1,000-case test per stratum
python run_measured_csi_probe.py                                  # DICHASUS 0c53 measured-channel proxy
python run_experiments.py --config configs/smoke.json     # quick run, ~10 s
python run_experiments.py --config configs/final.json     # full results, ~3-4 min
python run_experiments.py --config configs/final.json --figures-only   # redraw fig1-fig11 from saved CSVs
```

All commands are run from the repository root. Output folders are created automatically.

### What you should see

| Command | Time (tested machine) | Output |
|---|---|---|
| `python -m pytest` | ~3 s | `538 passed` (the frozen 3-page submission quoted 489 at ship time) |
| `python _tie_check.py` | ~1 s | `TOTAL ISSUES: 23` (documented ±1-ulp level-boundary artifacts vs exact-Fraction oracle) |
| `python run_improvements.py --large` | ~15 s | Debiased table, colored-noise ratio sweep, `(N × rho)` crossover & `B/bmax` invariance, N=16384 scaling |
| `python run_improvements.py --oos` | ~2 s | Disjoint OOS `R2_SEEDS` (3000–3029) & combined 60-seed calibration/margin tables with Wilson 95% CIs |
| smoke run | ~10 s | `results/smoke/` with `validation.csv`, `raw_runs.csv`, `summary.csv`, `environment.json`, `fig1`–`fig5` PNGs. Progress lines end with `finished in … s`. |
| final run | ~3–4 min | Same files in `results/final/`. They overwrite the committed results, which you can then compare with `git diff --stat results/final`. |

**Expected tolerance.** Allocations, bit totals, energies, agreement rates and calibration overspends are deterministic
and should match exactly (same seeds, same float operations). **Runtimes and speed-ups will differ on another
machine**, and also between runs on a shared machine. Expect the same picture: a large, roughly constant speed-up at moderate N (7× on the cloud VM, 14× on my laptop),
and little or no gain at ρ = 0.01. `raw_runs.csv` will therefore differ only in the timing columns.

## How data, seeds, parameters and test cases were chosen

- **Data.** These are synthetic 8-tap multipath channels from the course guide (`make_loading_case`). `g_true = |h|²/σ²`. `g_hat` is
  estimated from 20 averaged unit pilots and 20 independent noise-only observations. Both methods always receive the
  *same* `g` (either true or estimated), budget, gap and cap.
- **Seeds** (fixed in `src/data.py` before testing): development 0–19 (debugging and the agreement tests),
  validation 100–119, test 1000–1029, fresh calibration cohort 2000–2029, out-of-sample cohort `R2_SEEDS` 3000–3029. The seed cohorts are disjoint. Each case is a whole independent channel realisation.
- **Fixed model settings:** gap Γ = 9.8 dB (uncoded QAM at symbol-error rate ≈ 1e-7), `bmax` = 15, noise variance 0.1.
- **Chosen on validation only:** the energy per tone ρ in `E_max = ρN`. Rule: mean bits per tone closest to 5, a
  mid-range load. Candidates 10, 20, 40, 80, 160 gave 40 (see `results/final/validation.csv`).
- **Final test:** N ∈ {64, 256, 1024} × {true, calibrated} × 30 paired cases. The stress cases are a budget sweep
  (ρ = 0.01–40), a 4/20/100-pilot calibration test and a perfectly flat (all-ties) channel. There is also a scaling run up to N = 4096
  and the list-scan **ablation** (heap switched off, all else fixed).
- **Primary metric (declared in advance):** the paired speed-up `t_scan / t_heap` (larger is better), reported as a geometric mean with
  a 95% t-interval over independent cases.
- **Timing:** `time.perf_counter`, garbage collector off, 1 warm-up run, median of 5 repeats. Heap setup is included in its
  total and also reported separately.

## Limitations

- Synthetic channels, the gap approximation, and independent tones (no crosstalk). The greedy optimality proof needs
  separable costs.
- Timings come from one laptop, where background load adds noise. The heap's advantage depends on interpreted-Python versus NumPy overheads, not only on
  asymptotics.
- Planning on estimated `g` overspends the *true* energy (+8.9% on average with 20 pilots). This is a model and estimation
  issue that both methods share, and it is not a bug.
- Only the greedy core is reproduced. Campello's faster initialisation and the bit-removal steps are not.

## Research extension: uncertainty-aware loading

`src/robust.py` adds posterior gain scenarios from the observed pilot statistics and a CVaR-constrained greedy
allocation heuristic. `run_robust_experiments.py` compares it against plug-in, pooled-debiased, smoothed-plus-margin,
an exact finite-scenario optimizer for small cases, and an oracle reference. It writes paired raw and summary CSV files
plus `run_config.json` under condition- and cohort-specific folders within `results/robust/` by default.

The robust allocator guarantees feasibility only for its empirical CVaR surrogate over the supplied scenarios. It is
not globally optimal for the coupled risk constraint, and held-out true-channel evaluation is required to assess
calibration. The posterior assumes the repository's Gaussian tap model and a fixed tap-power decay of 2.0; use
`--true-delay-decay` to measure a channel-model shift and `--noise-color-db` for colored-noise stress. SciPy is
needed for `--milp-benchmark` and the simultaneous exact-binomial margin-calibration runner. Keep the validation and test cohorts separate, and freeze method settings before
evaluating the test cohort. See [`docs/robust_loading.md`](docs/robust_loading.md) and
[`docs/research_roadmap.md`](docs/research_roadmap.md), [`docs/model_note.md`](docs/model_note.md), and [`docs/literature_review.md`](docs/literature_review.md) for the research question, formal estimand, protocol, evidence, and preliminary prior-work map. A focused paper draft is in [`report/robust_loading_study.md`](report/robust_loading_study.md). The split-cohort calibration runner records its selected margin, candidate curve, raw cases, independent validation summaries, and environment under `results/margin_calibration/`. The CRC, simultaneous-bound, and SNR-envelope methods have separate results under `results/crc_margin_calibration/`, `results/simultaneous_margin_calibration/`, and `results/snr_envelope_calibration/`. Frozen evidence snapshots v1 and v2 are under `results/frozen_synthetic_study_v1/` and `results/frozen_synthetic_study_v2/`.

An interactive, plain-language comparison is available at [`report/interactive_project_explainer.html`](report/interactive_project_explainer.html). The measured-channel probe, data provenance, and limitations are documented in [`docs/measured_csi_probe.md`](docs/measured_csi_probe.md); run it with `python run_measured_csi_probe.py` after obtaining the CC BY 4.0 DICHASUS 0c53 data in `data/measured/dichasus-0c53/`.

Recreate the measured-probe figures from the saved summary using `python make_measured_figures.py`. In the HTML's **Explore figures** tab, the original synthetic runtime/calibration figures now appear side by side with their measured-probe counterparts.

## Interface

There is no graphical interface. The figures in `results/final/` are the demonstration, and `--figures-only` redraws them
from the saved CSVs. For a live demo, run the smoke config.

## Citations and assistance declaration

- J. Campello, "Practical bit loading for DMT," Proc. IEEE ICC, vol. 2, pp. 801–805, 1999.
- T. H. Cormen et al., *Introduction to Algorithms*, 3rd ed., MIT Press, 2009, ch. 6 (priority queues).
- The course mathematical guide (Track D) by D. Ramsook. The data generator follows its listing.

The paper PDF is **not** included (copyright).

**Assistance:** this project was developed with substantial help from a generative-AI assistant (Claude,
Anthropic), used under the module's AI policy. No external code or datasets were used. See the
statement in the report.

## Final measured-channel audit update

The recording-aware study is documented in [experiments/final_research_study/](experiments/final_research_study/README.md). It analyzes the ten locally available measured DICHASUS 0c5x recordings from one campaign and uses CSI/SNR-derived proxy outcomes. It does not establish physical link-safety or cross-campaign generalization. See the [independent audit](FINAL_INDEPENDENT_RESEARCH_AUDIT.md), [claims register](FINAL_RESEARCH_CLAIMS_REGISTER.md), and [manuscript package](paper/final_manuscript/README.md).

For portable verification, use [run_research.cmd](run_research.cmd); its default path runs tests and read-only result verification. The measured study is not part of the archival `run_all.cmd`. The prior runtime-summary discrepancy and corrected CSV-derived medians are documented in [the runtime erratum](experiments/final_research_study/RUNTIME_SUMMARY_ERRATUM.md). The IEEE conference-style manuscript is compiled and visually inspected as paper/final_manuscript/main.pdf; see its build log for the initial MiKTeX issues and successful direct-pdflatex build.
