# Preliminary literature map: uncertainty-aware discrete bit loading

This is a focused starting map, not a systematic review. It is intended to prevent broad novelty claims and to guide an advisor-reviewed search.

## Closest bit-loading and imperfect-CSI work

| Work | Objective and uncertainty | Method/guarantee | Relation to this project |
|---|---|---|---|
| Liu & Mathar (ISWCS 2008), [DOI 10.1109/ISWCS.2008.4726008](https://doi.org/10.1109/ISWCS.2008.4726008) | OFDM bit loading with channel-estimation uncertainty; soft channel estimates and a CRLB model. | Modified water-filling with rate cap, then non-iterative quantization. | Direct evidence that bit loading under uncertain channel estimates is established. Their frame-length/estimation-error analysis differs from our calibration of per-frame energy-violation risk. |
| Wong & Evans, *IEEE Transactions on Communications* 57(1), 232–241 (2009), [author-hosted paper](https://users.ece.utexas.edu/~bevans/papers/2008/resourceAllocPartialCSI/OptDownlinkResAllocTransComm2008.pdf) | Continuous and discrete ergodic weighted sum-rate allocation under imperfect CSI; total-power constraints and average BER for discrete rates. | Dual optimization using the distribution of partial CSI; reported near-optimality gaps for their formulations. | Establishes imperfect-CSI discrete-rate allocation at a broader OFDMA system level. Our focus is a single-link per-frame energy-budget violation objective and post-hoc calibration of a loading policy. |
| Ait Saadia, Dahmani & Maamoun, *International Journal of Electronics Letters* 10(3), 283–295 (2022), [article DOI](https://doi.org/10.1080/21681724.2021.1908610) | Discrete OFDM loading with imperfect CSI, uniform power, and finite constellation levels; maximize spectral efficiency under a target average BER. | Initialize from available CSI and iteratively unload subcarriers that violate the BER condition. | Particularly close on imperfect-CSI discrete bit loading. Its target is average BER, whereas our measured risk is whether true channel energy exceeds a per-frame budget. |
| Aggarwal et al., *IEEE Transactions on Signal Processing* 60(2), 558–572 (2012), [arXiv:1011.0027](https://arxiv.org/abs/1011.0027) | Expected utility, scheduling, power allocation, and discrete rate selection under generic CSI distributions. | Dual methods for continuous decisions and bounds/solutions for discrete mixed-integer cases. | Shows distribution-based uncertainty and discrete-rate optimization are established. Our policy calibration is narrower and single-link. |

## Statistical risk-control work

- Angelopoulos et al., [Conformal Risk Control](https://arxiv.org/abs/2208.02814), derives finite-sample marginal expected-loss control for bounded monotone losses under exchangeability. Its guarantee averages over the random calibration data and a new observation; it is not conditional risk control given a particular calibration set. We implemented this as `run_crc_margin_calibration.py` and observed why that distinction matters: one selected 6% margin had 121/1000 violations in its nominal test cohort despite a 6.9% CRC bound for marginal expected risk.
- The current `run_simultaneous_margin_calibration.py` instead forms exact one-sided binomial upper bounds with a Bonferroni correction across the full candidate margin grid. This gives a familywise confidence statement for data-dependent selection under the nominal iid synthetic distribution. It is a standard statistical construction applied to this decision problem; do not claim the correction itself as new theory.

## Preliminary contribution hypothesis

A defensible contribution candidate is an empirical comparison of (i) fixed engineering margins, (ii) Bayesian finite-scenario CVaR loading, (iii) marginal conformal-risk-control calibration, and (iv) simultaneous high-confidence binomial calibration for a monotone discrete loading policy. The candidate contribution is the risk/bit-yield characterization under a specified pilot model and controlled misspecification, with an explicit distinction between marginal expected-risk guarantees and high-confidence selection bounds.

The initial simultaneous-bound results are promising in the declared simulator: 11/1000 nominal violations, 4/1000 under 10 dB colored noise, and 8/1000 under tap-decay mismatch, with a calibration-selected 10% margin. These data do not establish radio generalization, and generic risk calibration already has a substantial literature. A systematic search must cover exact phrases and variants including “chance-constrained bit loading,” “robust OFDM loading,” “reliability-constrained resource allocation,” “conformal risk control wireless,” “PAC risk control,” and “finite-sample binomial calibration.”

## Review protocol still needed

1. Search IEEE Xplore, ACM DL, arXiv, Scopus/Web of Science, and Google Scholar using the terms above and citation chasing from the four closest works.
2. Record search dates, exact queries, inclusion criteria, duplicates, and excluded papers.
3. Extract each paper's CSI model, objective, budget semantics, BER/risk definition, discrete constraints, optimization method, guarantee type, and evaluation data.
4. Ask a wireless communications advisor to review the closest-work table before describing novelty.
5. Update the contribution or narrow the question if a prior study already uses exact binomial/conformal risk control for a closely related per-frame energy-violation objective.
