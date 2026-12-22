# Model note: pilot-limited integer bit loading

## Research estimand

For one transmission frame, choose an integer bit vector from pilot/noise observations before the true channel is known. The primary risk event is

\[
V = \mathbf{1}\{E(\mathbf b,\mathbf g_{\rm true}) > E_{\max}\},
\quad
E(\mathbf b,\mathbf g)=\sum_{i=1}^{N}\frac{\Gamma}{g_i}(2^{b_i}-1).
\]

The utility is total loaded bits, \(B=\sum_i b_i\). The research objective is to compare policies on the trade-off between mean delivered bits and the probability of a per-frame budget violation. The initial screening target is \(\Pr(V=1)\le 0.10\). This is an experimental target for the synthetic study, not a radio-standard requirement or a formal guarantee. The model uses a total per-frame energy budget, not a long-run average-power constraint.

## Synthetic data-generating process

- Default evaluation: \(N=64\), eight complex channel taps, 20 unit pilots and 20 independent noise-only observations per tone, \(b_{\max}=15\), \(\rho=10\) energy units per tone, and \(E_{\max}=\rho N=640\).
- Tap powers are \(p_\ell \propto \exp(-\ell/\delta)\), normalized to sum to one. The nominal profile has \(\delta=2\), taps are independent circular complex Gaussian, and the frequency response is the length-\(N\) DFT of the taps.
- Pilot observations are \(y_{pi}=h_i+n_{pi}\), with \(n_{pi}\sim\mathcal{CN}(0,\sigma_i^2)\). The channel estimate is their average. The noise variance estimate is the mean squared magnitude of 20 independent complex noise-only observations.
- The nominal condition has white noise with variance 0.1. The colored-noise stress condition has a 10 dB noise-variance dynamic range. The tap-mismatch condition generates true channels with \(\delta=4\), while calibration and posterior scenarios assume \(\delta=2\).
- The gap is \(\Gamma=10^{9.8/10}\). Energy and feasibility are assessed against the generated true channel, which is available only to the evaluator, not to the allocation policy.

## Policies and calibration rules

1. `smooth_5pct_margin`: smooth, first-order corrected channel estimate; load against 95% of the budget.
2. `calibrated_smooth_margin`: same estimate, with the margin selected on seeds 4000--4099 from \(\{0,0.02,\ldots,0.50\}\). The selection rule maximizes calibration mean bits among margins whose calibration Wilson 95% upper violation bound is at most 10%; if none pass, select the candidate with the smallest upper bound and then the highest mean bits.
3. `crc_smooth_margin`: conformal risk control with the finite-sample correction \((n\hat R_n+1)/(n+1)\) for bounded binary violation loss. This controls marginal expected risk over exchangeable calibration cases and a new case; it is not conditional on the realized calibration data.
4. `simultaneous_margin`: select the highest-bit candidate whose exact one-sided Clopper--Pearson upper bound, Bonferroni-adjusted across all 51 margins, is at most 10%. With 95% familywise confidence over the calibration sample, the selected policy's risk is at most the target under the same iid synthetic distribution.
5. `cvar_greedy_q99`: posterior scenario-CVaR greedy loading at confidence 0.99 using 128 gain scenarios per frame.

The 26-candidate Wilson heuristic has no simultaneous post-selection guarantee. CRC controls marginal expected loss over random calibration sets under exchangeability, but its selected 6% margin had 121/1000 violations in the single nominal test cohort; this illustrates the gap between marginal and conditional-on-one-calibration performance. The simultaneous exact-binomial procedure controls selection across all 51 candidates at familywise error 5%, conditional on the iid synthetic data-generating assumption.

## Cohorts, primary outcomes, and limitations

- Earlier heuristic calibration/test: seeds 4000--4099 / 5000--5999.
- CRC calibration/validation/test: seeds 7000--7099 / 7100--7199 / 8000--8999.
- Simultaneous-bound calibration/validation/test: seeds 11000--11099 / 11100--11199 / 12000--12999.
- Keep paired evaluation seed sets fixed across policies within each condition. Each fresh final test was run once after freezing its rule and settings; runners refuse to overwrite existing test summaries unless a separate output directory is selected.
- Primary outcomes: per-frame violation rate with a 95% Wilson interval, mean bits with a paired 95% interval, overspend distribution, and paired discordant violation counts between policies.
- Stress outcomes for all three calibration rules use the same selected margin from their nominal calibration cohort under 10 dB colored noise and delay-decay mismatch. The simultaneous-bound procedure also has separate calibration/validation/test runs at 4 and 100 pilots. These are synthetic sensitivity and transfer checks, not real measurement data.

For the earlier 8% heuristic, the 1,000-case nominal test observed 29 violations (Wilson 95% CI 2.0--4.1%), versus 169 for fixed 5% and 55 for CVaR. For CRC, the selected 6% margin had 121/1000 nominal violations (10.2--14.3%); this is not a contradiction of its marginal guarantee because that guarantee averages over random calibration sets, while this is one realized set. For the simultaneous-bound rule, the selected 10% margin had 11/1000 nominal violations (0.6--2.0%), 4/1000 under 10 dB colored noise (0.2--1.0%), and 8/1000 under delay mismatch (0.4--1.6%). The simultaneous-bound method had 154/1000, 97/1000, and 151/1000 violations for the fixed 5% baseline, and 62/1000, 56/1000, and 48/1000 for CVaR, respectively. With 4 pilots it selected 34% and had 7/1000 violations (versus 741 for fixed 5% and 224 for CVaR); with 100 pilots it selected 4% and had 4/1000 (versus 0 for fixed 5% and 9 for CVaR). The simultaneous method's formal guarantee applies to exchangeable cases from the nominal synthetic distribution; colored-noise and mismatch outcomes are stress-test evidence, not guaranteed risk control. Full paired outputs are stored with raw outcomes. Do not adjust either test-set policy using these results.

The synthetic tones share a common finite-tap channel and are dependent through the DFT. The posterior implementation factorizes a plug-in channel-noise likelihood approximation and samples noise variance separately; this is not the exact joint posterior. CVaR feasibility applies to the supplied finite scenario set only. No present result is a field deployment guarantee. The new SNR-envelope runner applies a Bonferroni-adjusted exact bound to every candidate margin in each declared noise stratum; under iid cases within each stratum, its selected margin meets the target with the stated familywise confidence in all declared strata. It does not cover unobserved noise values, other channel families, or arbitrary distribution shift. Before publication, obtain a systematic advisor-reviewed comparison with primary literature on imperfect-CSI, chance-constrained, and conformal risk-control methods and validate on measured or hardware data. The existing final cohorts are complete and must not be used for policy tuning.
