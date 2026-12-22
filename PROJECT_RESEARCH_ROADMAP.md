# Prioritized research roadmap

Ranked by scientific importance. The final recording-aware study is now executed: it decoded all 10 local records (out of 18 in the specification), ran causal estimator and policy comparisons, generated the report/dashboard/figures, and passed the project tests. It supports substantial master's research work but still does not establish physical energy calibration or independent-session generalization.

## Completed execution and remaining research gates

Completed in `experiments/final_research_study/`: local inventory reconciliation, source hashing and TFRecord CRC validation; recording-aware decoding and splits; causal estimator/policy evaluation; dependence diagnostics; benchmark/equivalence checks; figures, dashboard, report and tests. The official data host could not be resolved from this environment, leaving 0c5d?0c64 unavailable. The remaining high-priority gates are independent campaign acquisitions, instrumented pilot/noise-reference measurements, preregistered calibration/test design, independent literature review and advisor feedback. See the final report for detailed claims and limits.

## 1. Establish the measured-data estimand and obtain independent observations

The measured runs use CSI and reported SNR without the controlled pilot and noise-only observations assumed by the synthetic estimator. Obtain records with known transmitted pilots/power, noise-only or validated receiver-noise estimates, RF gain/AGC state, timestamps, session/campaign IDs and multiple independent positions/sessions. Decode each local 0c54–0c5a/0c5c record and verify specification, license, checksum and grouping first.

Define whether the target is model energy or physical transmit energy; calibrate units only if supported. Use session-grouped train/calibration/validation/test. Compare the proxy to a validated instrument/noise reference. Success requires reference agreement and held-out session results. More frames from one session do not solve temporal dependence.

## 2. Redesign calibration for dependence and explicit risk/utility

The 0c5b zero margin follows from zero calibration events and a yield-maximizing rule under a weak screen; rolling frames invalidate independent-binomial bounds. Predefine risk event (per-frame or per-session), severity loss, risk target and utility. Calibrate on independent sessions or a justified block structure; freeze candidates/settings and use post-selection-valid inference. Add an “insufficient calibration” outcome rather than assuming zero is safe. Report risk-yield frontiers and event severity.

Success means fresh sessions meet the prespecified risk target with dependence-valid intervals while retaining reported bit yield. Do not state a guarantee if exchangeability/independence assumptions fail.

## 3. Causal adaptive estimator and shift detection

Static-B prediction coverage fell to about 71% during movement. Compare trailing mean, exponential weighting and change-triggered resets using only information available before each allocation. Tune on calibration sessions only. Include warm-up, stale-estimate status, fallback and adaptation latency. Test on independent moving and static sessions without future leakage; report prediction coverage, risk, bits and overhead.

## 4. Generalization by record, position and campaign

Decode the remaining local records and identify distinct sessions. Use leave-one-recording-out and external-campaign tests; never random-split adjacent frames. Report independent acquisition-unit counts and cluster/bootstrap uncertainty at that level. Same-family records may share equipment/environment, so broader acquisition may be needed.

## 5. Correctness and computational optimization

Keep scan as reference for the nominal separable objective. Expand randomized/property and boundary tests, exact-rational checks, memory reporting and identical-input timing. Compare heap, threshold, vectorized and compiled implementations including setup. For CVaR, define the coupled risk optimization and compare heuristic regret to exact/MILP where tractable; report solver status/gap. Do not present CVaR surrogate feasibility as unknown-channel guarantee.

## 6. Statistical design

Plan calibration/test sizes from the target risk and interval width using independent units. For synthetic iid cases report exact/Wilson intervals; for measurements use session/block-aware intervals justified by data. Sensitivity-check block size and avoid treating 20 cases as reliability proof. Preserve untouched test sets.

## 7. Novelty review and publication

docs/literature_review.md is preliminary, not systematic. Search primary work on bit loading with imperfect CSI, chance-constrained and distributionally robust allocation, conformal risk control, robust OFDM loading and algorithmic selection. Log databases, queries, dates, criteria and citation chaining. Build a comparison of objective, assumptions, guarantee, algorithm and evaluation data. Heap use is standard; a candidate contribution around calibrated risk/utility under realistic observations remains a hypothesis.

Publication gate: narrow contribution, advisor review, systematic novelty positioning, session-level measured evidence, frozen final test, reproducible scripts/config/data provenance, licensing/attribution, and no unsupported physical wording.
