# Simulated independent peer review

These are simulated reviews for preparation, not external peer review.

## Reviewer 1: mathematics and optimization

**Recommendation: Major revision for an applied engineering venue; not suitable as a theory paper.**

### Main concerns

1. The greedy proof is sound only for the separable nominal objective with monotone per-tone marginal costs. It does not cover the scenario-CVaR objective, despite the broader project framing.
2. The manuscript's exact-arithmetic story must not imply strict binary64 feasibility. The tie checker finds 23 one-bit oracle differences. An independent exact-binary-input stress check found 24 tiny over-budget cases across 85 tested boundary cases, though the scan and heap agreed in all 85.
3. Complexity must include heap initialization, bit count B, and bmax saturation. Threshold allocation has different boundary behavior and should not be called a universally equivalent implementation.

### Minor concerns

- Define tie-breaking and finite input assumptions explicitly.
- Separate exact mathematical optimality from finite-precision behavior.
- Avoid using the word “optimal” without the model qualifier.

### Missing evidence / corrections

- Add a conservative numerical-feasibility mode and tests if strict budget safety is a product requirement.
- Preserve the exact Fraction discrepancy table in the audit. Do not silently rewrite old outputs.

## Reviewer 2: wireless communications and experiment

**Recommendation: Major revision; reject as a physical link-adaptation claim.**

### Main concerns

1. DICHASUS is channel-sounder CSI, not an end-to-end transmitter experiment. The study has no controlled pilot/reference power, independent noise-only sample, RF chain calibration, BER, or physical energy reading.
2. CSI/SNR-derived energy should be called a model proxy in every title, abstract, plot and conclusion where a reader could mistake it for physical RF energy.
3. The ten recordings come from one campaign. GNSS drift and approximate mixed-route phase boundaries limit location/phase claims.
4. The eight absent records matter for completeness. The report correctly says they were not retrieved; a final article must include a source inventory and license attribution.

### Minor concerns

- State that antenna 0 is used by the scalar allocator; do not imply 32-antenna combining.
- Describe timestamp sorting within each file only.
- Distinguish sounder snapshots from pilot observations.

### Missing evidence / corrections

- For a physical risk claim, collect known transmitted pilots/power, independent noise reference, AGC/RF-chain metadata, and multiple independent campaigns.

## Reviewer 3: statistics and contribution

**Recommendation: Reject as a novelty-led journal article; suitable as a dissertation chapter or applied engineering evaluation after revision.**

### Main concerns

1. The 0c5b exact-binomial/Bonferroni screen assumes iid cases. Consecutive CSI frames are dependent, so its nominal coverage does not apply to the observed trace.
2. The final calibration screen also treats frame outcomes as binomial. The dependence-aware “insufficient recordings” status is appropriate; no formal measured risk guarantee is demonstrated.
3. Candidate selection maximizes mean bits under a nominal frequency screen. Severity is reported but not directly optimized. The study therefore does not demonstrate a superior severity/yield calibration method.
4. The block bootstrap is non-overlapping in implementation and remains descriptive; block resampling does not create independent campaigns.
5. Heap use is standard. A small, scoped literature map cannot support a broad novelty claim.

### Minor concerns

- Report policy comparisons as one-campaign descriptive summaries and name their denominators.
- Current runtime artifact lacks CPU/OS-build metadata and uses three repeats.
- Clarify that test-stream adaptive methods use past outcomes from each held-out stream and are online adaptations, not fixed independent calibration.

### Missing evidence / corrections

- Conduct a systematic multi-database literature search.
- Pre-register calibration loss, target and selection rule; acquire independent campaign-level calibration and test data.
- Separate policy selection from a fresh untouched test cohort.
