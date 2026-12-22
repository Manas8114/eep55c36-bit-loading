# Methodology summary

## Allocation model

For tone i, gain g_i > 0, gap Gamma > 0 and integer bits b_i in [0,bmax], modeled energy is E_i=(Gamma/g_i)(2^{b_i}-1). The budgeted problem maximizes sum_i b_i subject to the sum of modeled energies not exceeding Emax. In measured studies, g and E are CSI/SNR-derived model quantities; no RF power or joules were measured.

## Greedy proof

The marginal costs on tone i are c_{i,k}=(Gamma/g_i)2^{k-1} and increase with k. For any total of B bits, selecting the B smallest costs across all tones is minimum-cost because the per-tone costs are prefix ordered. Those B increments can be arranged as valid per-tone prefixes. If their cumulative cost is feasible, B bits are feasible; if the next smallest increment exceeds the remaining budget, every B+1-bit allocation costs at least that much. Thus the greedy procedure maximizes total bits. Coupled constraints, crosstalk, risk objectives, and non-separable energy models are outside the proof.

## Implementations

The NumPy scan selects an eligible minimum in O(N) for each increment: O(NB) total. The heap uses O(N) heap construction plus O(log N) per increment: O(N+B log N). A Python-list scan separates container/loop effects from heap selection. The vector threshold implementation uses monotone bisection and a boundary completion; binary floating-point boundary differences remain possible.

## Data pipeline and estimate

Each DICHASUS file is CRC-checked and hashed separately. Full 32 x 1024 x 2 CSI dimensions are decoded; antenna 0 is selected for the scalar allocator. Timestamps are sorted within, never across, recording boundaries. The final estimator uses only prior CSI frames and a scalar noise proxy derived from prior reported SNR. The first 20 frames initialize channel histories. Train/calibration/validation/test files are disjoint, but all belong to one campaign. Online rolling policies use only earlier frames in the same held-out recording and are descriptive test-stream adaptations.

## Calibration and uncertainty

The 0c5b procedure uses a 51-margin candidate grid and a Bonferroni-adjusted Clopper-Pearson screen, then selects the highest-bit candidate passing a 10% screen. This selection is only valid under iid calibration cases from the same distribution. The trace is serially dependent, so its intervals do not establish measured risk. The final study retains a nominal iid screen for comparison but explicitly returns insufficient independent recording evidence. It reports severity/yield summaries and non-overlapping block bootstrap sensitivity; it does not use a formal conformal guarantee.

## Runtime and figures

The final study benchmarks identical CSI-derived gain profiles with three repeats including setup. Figure regeneration is handled by `generate_figures.py`, which reads the saved inventory, runtime, risk-yield and 0c5b policy CSVs. Source CSV extracts used for tables are under `tables/`.
