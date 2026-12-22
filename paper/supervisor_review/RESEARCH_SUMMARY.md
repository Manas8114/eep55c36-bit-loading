# Research summary for supervisor review

## Research question

Can replacing repeated per-tone minimum scans with a binary min-heap preserve the standard discrete greedy bit-loading decisions on tested workloads while reducing runtime, and what can recording-aware evaluation of measured CSI/SNR-derived proxies say about estimator and calibration behavior?

## Model and methods

The nominal model maximizes integer bits over N tones under a separable energy budget, with per-tone cap b_max and positive SNR gap Γ. Each next bit on tone i has marginal model cost (Γ/g_i)2^(b_i). Increasing per-tone marginal costs make selecting the cheapest currently eligible increment optimal for the stated nominal objective. The NumPy scan is O(NB); a heap costs O(N+B log N), including construction. Floating-point comparisons retain boundary caveats.

The project includes controlled synthetic studies and a separate, recording-aware analysis of 10 local DICHASUS 0c5x recordings. The final measured study validates TFRecord data and preserves file identity, uses causal estimators, and evaluates policies against CSI/SNR-derived proxy energy. All recordings are from one measurement campaign.

## Verified results

- 5,627 valid decoded frames across 10 local recordings; the copied specification lists 18, with eight unavailable locally.
- Scan and heap agreed on 50/50 tested measured-derived profiles; 20 small brute-force checks had no failures.
- Setup-inclusive median speed-ups were 4.97x (64 tones), 6.62x (256), 6.24x (512), and 7.79x (1,024) for the recorded workload protocol.
- 34 policies were evaluated on the same 794 held-out scored frames. Observed proxy-budget violation rates ranged from 0.756% to 4.912%.
- The dependence-aware calibration procedure abstains when there are too few independent recording units to support its requested status.
- Constructed numerical boundary checks found one-bit scan/oracle disagreements and tiny strict-budget exceptions. The implementation retains binary64 stopping behavior without conservative outward rounding.

## Contribution and limitations

The contribution is an integrated, traceable engineering evaluation of a standard heap optimization, plus descriptive measured-channel proxy analysis and honest calibration-abstention evidence. The heap and calibration families are not claimed as new algorithms. These results do not validate physical transmitter energy, BER/PER, deployment safety, or independent-campaign generalization. The literature search is scoped rather than systematic. The full audit and manuscript state remaining limitations and publication gates.

## Intended academic outcome

A master's dissertation chapter or applied engineering evaluation is plausible after supervisor review. Journal novelty is not established, and the current data do not support a physical link-safety claim. The IEEE conference-style manuscript PDF is compiled and visually inspected. It is supplied with its LaTeX source; target-venue requirements remain for supervisor review.
