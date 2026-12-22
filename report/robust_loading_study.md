# Calibrated Bit Loading Under Channel Uncertainty: A Synthetic Study

## Abstract

Finite-pilot channel estimates can cause an integer bit-loading policy to underestimate the energy required by its allocation. This study compares fixed safety margins, posterior scenario-CVaR, conformal risk control, and simultaneous exact-binomial calibration for a monotone margin-controlled loading policy. On a synthetic 64-tone channel model, a 95% familywise Clopper–Pearson screening rule selected a 10% planning margin using 100 calibration frames and zero observed violations (simultaneous upper bound 6.7%). On a fresh 1,000-frame nominal test, it produced 11 energy-budget violations (1.1%, Wilson 95% CI 0.6–2.0%), versus 62 (6.2%) for scenario-CVaR and 154 (15.4%) for a fixed 5% margin. The same selected margin produced 4/1,000 violations with 10 dB colored noise and 8/1,000 under a tap-decay mismatch. It averaged fewer bits than the fixed 5% margin and slightly fewer than CVaR in the nominal and mismatch settings. A separate conformal risk-control calibration illustrates the distinction between marginal risk guarantees and conditional risk for one realized calibration set. Results are limited to the declared synthetic generator; they do not establish deployment performance or novelty relative to the full literature.

**Updated principal finding.** A second calibration rule now controls risk over a declared three-level noise-variance envelope. It selected a 16% shared margin with a 10.0% worst adjusted calibration bound and produced 0/1,000, 4/1,000, and 8/1,000 violations in fresh tests at variances 0.1, 0.2, and 0.3. See “Calibration across a declared noise envelope” below. This is the more informative robustness result; the original single-distribution calibration does not cover the low-SNR shift.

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

## Independent replication and SNR shift

A second calibration replicate used 200 nominal calibration cases, selected the same 10% margin with an 8.0% simultaneous upper bound, and produced 11/1,000 nominal test violations (1.1%, Wilson 95% CI 0.6--2.0%). The first replicate had 11/1,000 as well. This repeatability is specific to the simulator. The second test also had 9/1,000 violations under 10 dB colored noise, 10/1,000 under tap-decay mismatch, and 4/1,000 under both shifts together.

A held-out evaluation-noise sweep is a more cautionary result: keeping the selected nominal policy fixed, variance 0.03 gave 2/1,000 violations (0.2%, 0.1--0.7%), while variance 0.3 gave 97/1,000 (9.7%, 8.0--11.7%). This is near the nominal 10% risk target and the confidence interval crosses that target. Because this is a distribution shift, the calibration guarantee does not apply. This suggests an SNR-stratified policy or a predeclared uncertainty-set calibration experiment as necessary next work.

The raw artifacts and plots are retained in the `*cal14000*` directories. They are also captured in the v2 freeze archive. The next publication-quality step is external validation on measured channels with session-level splits and a valid observation/noise model; the available DICHASUS static-position data are not by themselves a direct substitute for the simulator's pilot observations.

## Calibration across a declared noise envelope

To address the low-SNR boundary, `run_snr_envelope_calibration.py` fits one shared planning margin against three declared noise variances (0.1, 0.2, 0.3). It corrects over all 51 candidate margins and all three strata (153 exact one-sided binomial bounds) at 5% familywise error, and requires every stratum's upper bound to meet the 10% target. Using 100 calibration frames per stratum, it selected 16%; the worst adjusted upper bound was 10.0%. This statement assumes iid frames within each declared synthetic stratum and gives no guarantee between or outside the tested strata.

| Noise variance | Envelope margin | Fixed 5% margin | Scenario-CVaR q=.99 |
|---:|---:|---:|---:|
| 0.1: violations / 1,000 | 0 (0.0%; 0.0--0.4%) | 153 (15.3%; 13.2--17.7%) | 50 (5.0%; 3.8--6.5%) |
| 0.1: mean bits | 177.6 | 186.3 | 182.7 |
| 0.2: violations / 1,000 | 4 (0.4%; 0.2--1.0%) | 274 (27.4%; 24.7--30.2%) | 61 (6.1%; 4.8--7.8%) |
| 0.2: mean bits | 132.7 | 140.2 | 136.7 |
| 0.3: violations / 1,000 | 8 (0.8%; 0.4--1.6%) | 377 (37.7%; 34.7--40.7%) | 71 (7.1%; 5.7--8.9%) |
| 0.3: mean bits | 109.8 | 116.5 | 112.9 |

This result addresses the observed shift by paying a bit-yield cost: compared with CVaR, the envelope margin averages 5.1, 4.0, and 3.1 fewer bits across the respective strata. It is not evidence that an arbitrary robust margin will generalize; the variance envelope was specified explicitly and only tested under the same synthetic channel generator. All calibration/test rows and configuration are in `results/snr_envelope_calibration/N64_p20_vars0.1-0.2-0.3_cal18000n100/`.

## Measured-channel proxy probe

We additionally ran a limited probe on 310 public DICHASUS CSI snapshots recorded over 26.4 seconds at a static transmitter position. The first 20 consecutive CSI records formed a channel estimate; the remaining 290 frames were evaluated on antenna 0 across 1,024 subcarriers. At a budget selected to target five bits per tone, plug-in, fixed 5%, and the 16% synthetic-envelope margin had 0/290 observed violations and mean allocations of 5,120, 5,050, and 4,882 bits per frame. Scan and heap agreed in all frames, with median speedups of 13.15x, 13.05x, and 13.03x. The margin reduced bit yield without reducing observed violations in this particular trace.

This is a **measured-channel proxy**, not a validation of the pilot/noise-only model: the CSI snapshots are not transmitted pilots, the per-antenna SNR is collapsed to a scalar noise proxy, and the 290 test frames are temporally dependent observations from one static position. The margins were not calibrated on this record. These descriptive results do not carry the synthetic calibration guarantee and do not establish population risk. Dataset provenance, parser, configuration, and raw results are available under `data/measured/dichasus-0c53/`, `src/tfrecord_minimal.py`, `run_measured_csi_probe.py`, and `results/measured_csi_0c53/`.
