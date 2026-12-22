# Point-by-point author response to simulated reviewers

These responses describe manuscript corrections made in this draft and work that remains open. They do not imply that peer review occurred.

## Reviewer 1: mathematics and optimization

**Concern: greedy proof is overgeneralized.** We restrict the proof to the separable nominal energy model, increasing per-tone marginal costs, finite bmax, and no coupled constraints. The robust/CVaR implementation is explicitly called a heuristic for a finite scenario surrogate and is excluded from the theorem.

**Concern: exact floating-point feasibility.** We now report that scan and heap agree on tested inputs, but both can differ by one bit from exact arithmetic at constructed boundaries. The exact-binary-input audit found tiny over-budget cases in 24 of 85 stress cases, with maximum relative excess about 5.6e-17. This finding is disclosed in the manuscript and audit. No historical results were changed. A conservative outward-rounded check remains future implementation work.

**Concern: complexity and threshold method.** Heap cost includes O(N) construction and O(log N) per increment; the scan is O(NB). Threshold is described as a separate bisection implementation with its own floating boundary caveats.

## Reviewer 2: wireless communications and experiment

**Concern: energy proxy could be confused with real energy.** The title, abstract, captions, results, and limitations call it a CSI/SNR-derived model proxy. We state that there are no transmitter-power, RF-chain, pilot-reference, noise-only, BER or physical-energy measurements.

**Concern: campaign and phase scope.** The manuscript states one campaign, approximate GNSS-informed boundaries, per-file timestamp sorting, antenna-0 use, and 8 missing records. The official license and DOI are included.

**Remaining requirement.** Physical validation requires an instrumented acquisition with known pilot/transmit power, independent receiver noise reference, RF/AGC state, and several independent campaigns. This has not been completed.

## Reviewer 3: statistics and contribution

**Concern: iid screens and dependence.** We explicitly limit Clopper-Pearson, CRC, and simultaneous-binomial statements to their iid/exchangeability assumptions. They are not claimed for the measured traces. The final study returns “insufficient independent recordings.” The bootstrap is identified as non-overlapping and descriptive.

**Concern: severity/yield selection.** The manuscript now states that severity is measured/reported but not directly optimized in the margin selector. A generally superior severity/yield calibration rule is not established.

**Concern: novelty and review scope.** The paper labels the review as scoped rather than systematic, describes the heap as standard engineering, and recommends a dissertation chapter/applied engineering format. A full multi-database search and advisor review remain necessary.

**Remaining requirement.** Independent campaign-level calibration/test data and a pre-registered risk objective are needed before any population calibration claim.
