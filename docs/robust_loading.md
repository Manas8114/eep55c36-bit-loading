# Research extension: risk-aware bit loading

## Research question

Can a bit loader that accounts for uncertainty in pilot-derived channel gains
reduce true energy-budget violations while retaining more bits than fixed
safety-margin rules?

The first study uses the repository's separable gap-energy model

\[
E(\mathbf b,\mathbf g)=\sum_i\frac{\Gamma}{g_i}(2^{b_i}-1),
\qquad b_i\in\{0,\ldots,b_{\max}\}.
\]

Given pilot observations and a budget \(E_{\max}\), the risk-aware allocator
seeks a high-bit allocation subject to a predictive upper-tail energy measure
staying within the budget. The implementation uses empirical CVaR at a declared
confidence level as a conservative risk surrogate and a greedy heuristic; it
does not guarantee a globally maximum bit count.

## Current implementation

- `src/data.py` now retains the averaged complex pilot estimate, per-tone
  noise-only variance estimate, pilot count, and tap count in `LoadingCase`.
- `src/robust.py::posterior_gain_scenarios` samples channel taps conditional on
  those observations under the configured Gaussian tap prior and samples
  per-tone noise variance under a Jeffreys-prior inverse-gamma model. It does
  not use the generated true channel. The channel posterior plugs in the
  observed variance estimate, then samples noise variance separately; this is
  a factorized approximation, not the exact joint posterior.
- `src/robust.py::allocate_cvar_greedy` adds the next bit with the smallest
  empirical CVaR increase and stops before empirical CVaR exceeds the budget.
  This is a risk-feasible greedy heuristic for the sampled CVaR surrogate; it
  is **not** claimed globally optimal, and CVaR feasibility does not itself
  establish real-world chance-constraint calibration.
- `src/robust.py::allocate_cvar_exact_small` is an exhaustive branch-and-bound
  optimum for the finite-scenario CVaR problem at up to 8 tones. The runner
  exposes it only for at most 6 tones and `bmax <= 4`, giving a reference for
  measuring greedy bit regret.
- `run_robust_experiments.py` evaluates paired plug-in, pooled-debiased,
  smoothed-estimate-plus-5%-margin, CVaR-greedy, and true-channel oracle
  allocations. It writes raw per-case and summary CSV files with Wilson
  intervals for held-out over-budget rates.

## Reproducible protocol

The runner reserves seeds 4000–4199 for validation and 5000–5999 for the final
test cohort. Run validation while developing; freeze code, confidence level,
pilot count, budgets, and channel/noise settings before using the test cohort.
Each condition writes to a labeled subdirectory with raw, summary, and
`run_config.json` artifacts. The test command should be run once for each
preregistered condition and its raw output retained. Defaults are 64 tones,
20 pilots, 128 posterior scenarios,
and a 99% CVaR level. These are starting settings, not validated paper claims.

Example commands:

```powershell
python run_robust_experiments.py --cohort validation --cases 20
python run_robust_experiments.py --cohort test --cases 1000 --scenarios 256
python run_robust_experiments.py --cohort test --cases 1000 --scenarios 256 --noise-color-db 10
python run_robust_experiments.py --cohort test --cases 1000 --scenarios 256 --true-delay-decay 4
python run_robust_experiments.py --cohort validation --cases 20 --tones 6 --bmax 4 --exact-small-benchmark
```

The `--true-delay-decay 4` command deliberately evaluates a channel profile
shifted from the posterior's assumed decay of 2.0. The exact-small command
compares greedy output with an exhaustive empirical-CVaR optimum. Colored noise
and channel-profile mismatch are separate stress conditions. The `oracle_reference` uses the true channel
and is only an upper reference, never an implementable policy.

## Publication work still required

1. Establish a precise contribution after a primary-source literature review;
   do not describe the greedy heap as novel.
2. Derive and state the posterior assumptions and the exact empirical CVaR
   convention. Analyze how finite scenario count affects risk estimates.
3. Use the exact small-tone solver to quantify greedy regret, then compare
   against a stronger solver-based benchmark and derive a performance bound
   before claiming optimality.
4. Choose reliability and utility targets before final evaluation. Determine
   test-cohort size from the desired confidence-interval width, especially for
   low over-budget probabilities.
5. Add broader channel and noise models, ablations, and (if access and usage
   rights permit) independently sourced or measured channel data. Otherwise
   limit conclusions to the tested synthetic model and report misspecification
   results prominently.
6. Revise the IEEE-style manuscript around this focused contribution and audit
   every novelty, deployment, and physical-layer claim against primary sources.

Numerical results are tracked in `docs/progress.md` with cohort, seed count, and
limitations. Do not copy the initial validation results into a paper as reliability
claims; the held-out test cohort must remain unused until the protocol is frozen.

## MILP benchmark and revised evidence

`allocate_cvar_milp` formulates the finite-scenario problem with one binary choice per tone and a Rockafellar–Uryasev CVaR linearization. It uses SciPy/HiGHS (`scipy>=1.11`) and reports solver status and MIP gap. This is a finite-scenario benchmark; it does not optimize the unknown true-channel risk. Use `--milp-benchmark` only when solver runtime is acceptable. For small instances, compare it with `--exact-small-benchmark`.

The empirical upper-tail CVaR implementation uses fractional weight at the tail cutoff, consistent with the standard empirical tail mass when `(1-confidence) * scenario_count` is noninteger. This detail affects reported allocations and is included in the run configuration.

Current validation evidence and the gated research plan are maintained in [`docs/progress.md`](progress.md) and [`docs/research_roadmap.md`](research_roadmap.md). The present synthetic evidence does not establish a calibrated real-world violation rate or publication-level novelty.


## Split-cohort calibrated-margin study

`run_margin_calibration.py` chooses a smooth-estimate planning margin on seeds 4000--4099, then compares it with fixed 5% and posterior CVaR on seeds 4100--4199. It supports preregistered channel/noise stress conditions and the reserved 5000--5999 final cohort. The frozen final study has been run once per declared condition; results, paired comparisons, and configs are in `results/margin_calibration/`. The script prevents accidental overwrite of an existing test summary. See [`docs/model_note.md`](model_note.md) for the frozen estimand and limitations. The calibration-grid Wilson bounds screen candidates; they are not simultaneous confidence bounds after selecting among 26 margins.
