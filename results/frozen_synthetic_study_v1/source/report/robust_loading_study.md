# Calibrated Bit Loading Under Channel Uncertainty: A Synthetic Study

## Abstract

Finite-pilot channel estimates can cause an integer bit-loading policy to underestimate the energy required by its allocation. This study compares fixed safety margins, posterior scenario-CVaR, conformal risk control, and simultaneous exact-binomial calibration for a monotone margin-controlled loading policy. On a synthetic 64-tone channel model, a 95% familywise Clopper–Pearson screening rule selected a 10% planning margin using 100 calibration frames and zero observed violations (simultaneous upper bound 6.7%). On a fresh 1,000-frame nominal test, it produced 11 energy-budget violations (1.1%, Wilson 95% CI 0.6–2.0%), versus 62 (6.2%) for scenario-CVaR and 154 (15.4%) for a fixed 5% margin. The same selected margin produced 4/1,000 violations with 10 dB colored noise and 8/1,000 under a tap-decay mismatch. It averaged fewer bits than the fixed 5% margin and slightly fewer than CVaR in the nominal and mismatch settings. A separate conformal risk-control calibration illustrates the distinction between marginal risk guarantees and conditional risk for one realized calibration set. Results are limited to the declared synthetic generator; they do not establish deployment performance or novelty relative to the full literature.

## Related work and contribution

Imperfect-CSI bit loading is established prior work. Liu and Mathar study bit loading with uncertain CSI using soft channel estimates and a CRLB model; Wong and Evans treat discrete ergodic rates under imperfect CSI; Ait Saadia et al. study discrete loading with imperfect CSI under an average-BER target; Aggarwal et al. optimize expected utility with discrete rate decisions under CSI distributions. [See the literature map](../docs/literature_review.md) for the comparison and references.

Conformal Risk Control provides a generic marginal expected-loss guarantee for bounded monotone losses under exchangeability. Its guarantee is over the random calibration sample and the next observation, not conditional on one realized calibration set. The familywise exact-binomial selection in this study is a separate high-confidence method: it corrects risk bounds across the full candidate margin grid. Neither risk-control construction is claimed as new statistical theory.

The main result is not a new bit-loading objective or a new general risk-control theorem. It is a reproducible comparative study of how calibration guarantees change the energy-risk/bit-yield trade-off for finite-pilot discrete loading, with channel/noise mismatch checks. The research question, model, assumptions, and publication gates are specified in [`docs/model_note.md`](../docs/model_note.md), [`docs/research_roadmap.md`](../docs/research_roadmap.md), and [`docs/literature_review.md`](../docs/literature_review.md).

The primary implementation is `run_simultaneous_margin_calibration.py`. Calibration uses 100 fresh nominal synthetic cases and chooses the highest-bit margin whose exact one-sided Clopper–Pearson bound, Bonferroni-adjusted across 51 margins, is at most 10% with familywise error 5%. The selected 10% margin had a 6.7% simultaneous upper bound. Independent validation and final test cohorts are disjoint. The theorem-level statement relies on iid/exchangeable frames from the nominal generator; it does not cover distribution shift.

![Risk-utility calibration curve](../results/simultaneous_margin_calibration/N64_b15_rho10_p20_risk0.1_family0.05_noise0_decay2/simultaneous_risk_utility.png)

## Final synthetic test

| Condition | Simultaneous margin | Fixed 5% margin | Scenario-CVaR q=.99 |
|---|---:|---:|---:|
| Nominal: violations / 1,000 | 11 (1.1%; 0.6–2.0%) | 154 (15.4%; 13.3–17.8%) | 62 (6.2%; 4.9–7.9%) |
| Nominal: mean bits | 183.5 | 187.3 | 183.8 |
| 10 dB colored noise: violations / 1,000 | 4 (0.4%; 0.2–1.0%) | 97 (9.7%; 8.0–11.7%) | 56 (5.6%; 4.3–7.2%) |
| Colored noise: mean bits | 199.1 | 203.0 | 202.0 |
| Delay mismatch: violations / 1,000 | 8 (0.8%; 0.4–1.6%) | 151 (15.1%; 13.0–17.5%) | 48 (4.8%; 3.6–6.3%) |
| Delay mismatch: mean bits | 184.2 | 188.0 | 184.5 |

The paired outputs are available under `results/simultaneous_margin_calibration/`. In the nominal test, CVaR had 54 violations in cases where the simultaneous margin did not, while the simultaneous margin had 3 violations in cases where CVaR did not; it reduced overall risk by 5.1 percentage points while carrying about 0.31 fewer bits. In the mismatch condition CVaR had 41 unique violations versus one for the simultaneous margin; overall risk fell by 4.0 points with 0.28 fewer bits. Under colored noise, CVaR had 53 unique violations versus one for the simultaneous margin; overall risk fell by 5.2 points, with about 2.8 fewer bits. Compared with the fixed 5% baseline, it consistently traded roughly 3.8 bits per case for a substantially lower observed violation rate.

## Pilot-count sensitivity

The simultaneous-bound rule was recalibrated separately for 4 and 100 pilots, then tested on fresh 1,000-case cohorts. The 4-pilot condition selected a 34% margin and recorded 7 violations (0.7%, Wilson 95% CI 0.3?1.4%), compared with 741/1000 (74.1%) for fixed 5% and 224/1000 (22.4%) for CVaR. Mean bits were 163.6, 188.2, and 168.6, respectively. With 100 pilots, it selected 4% and recorded 4/1000 (0.4%, 0.2?1.0%), compared with 0/1000 (0?0.4%) for fixed 5% and 9/1000 (0.5?1.7%) for CVaR. Mean bits were 187.8, 187.1, and 187.9. Each pilot setting has its own calibration rule and test output; these are distinct operating conditions, not pooled cases.

## Limitations and next work

The 10% target and 64-tone, 20-pilot setting are a focused first study. The simulator uses a finite-tap synthetic channel and correlated tones; the posterior CVaR comparator factorizes a plug-in channel/noise approximation. The stress tests are synthetic and do not establish robustness to real propagation or hardware effects. A larger study must add pilot/SNR grids, more channel families, dependence ablations, and measured or SDR data with proper session-level splits. The literature map is preliminary; advisor review and a systematic search are required before a novelty claim or submission.
