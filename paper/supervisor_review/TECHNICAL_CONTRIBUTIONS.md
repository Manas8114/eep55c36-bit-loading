# Technical contributions and evidence status

## Established contributions

1. A mathematical argument for cheapest-increment greedy optimality under the stated separable cost, integer bound, positive-gain and nondecreasing marginal-cost assumptions.
2. A binary-heap implementation with O(N) construction and O(log N) per selection/update, compared with O(N) per NumPy scan increment. This is standard data-structure engineering, not a new heap algorithm.
3. An audited, CRC/hash-checked and recording-preserving pipeline for the ten locally available measured DICHASUS records.
4. A source-linked result package with test, runtime, risk/yield, calibration and phase outputs.

## Supporting experimental findings

- 50/50 tested scan/heap profile agreements and zero failures in 20 small brute-force cases.
- Measured workload median runtime ratios as enumerated in `RESEARCH_SUMMARY.md`; ratios include setup and are run-specific.
- Descriptive CSI/SNR proxy policy variation across recordings/phases; current dependence-aware calibration reports insufficient independent recordings.
- Numerical boundary caveats documented in the claims register and manuscript.

## Incomplete components

- No independent measurement campaign or controlled pilot/noise-only ground truth.
- No physical power, BER/PER, or end-to-end radio validation.
- No severity-optimal calibration selector or established single best risk/yield policy.
- No independently verified strict floating-point feasibility contract at every binary64 boundary.
- Novelty search is scoped, not systematic; publication novelty remains unproven.
- Local LaTeX PDF build is pending a working TeX environment.

## Limitations

Ten recordings are nested within one campaign; frames are dependent, some phase boundaries are approximate, and eight specified files are unavailable locally. Energy is a CSI/SNR-derived proxy. Hardware/timing metadata for this final run are incomplete. Simulated reviewer comments are not peer review.
