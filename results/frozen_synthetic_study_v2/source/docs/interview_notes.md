# Interview notes (5 minutes)

Backup if the live demo fails: `results/final/fig2_main_comparison.png`, `fig4_stress_budget.png`,
`summary.csv` and the terminal screenshots in `docs/screenshots/` are committed at tag `v1.0-submission`.

## 1. Two-minute explanation (with Fig. 2)

1. **Problem.** In DMT, each tone *i* has a channel-to-noise ratio g_i. A tone carrying b bits needs energy
   e_i(b) = (Γ/g_i)(2^b − 1). The task is to maximise the total bits Σb_i subject to Σe_i ≤ E_max and integer b_i ≤ bmax.
2. **Baseline (Campello's greedy core).** One more bit on tone i costs Δ_i = (Γ/g_i)·2^{b_i}, which doubles each time.
   Repeatedly buy the cheapest affordable bit (`np.argmin`, ties go to the lowest index) and stop when the cheapest is unaffordable.
   It is optimal for this separable model because each tone's costs increase.
3. **My change.** Only the selection step changes: a min-heap of (cost, index) replaces the full scan. The cost per bit
   drops from O(N) to O(log N), with O(N) setup. The tuple ordering keeps the same tie rule, so the output should be
   identical.
4. **Finding.** The allocations were identical in all 1,186 runs. On my laptop the heap is 13–14× faster at N = 64–1024 and 16.7× at 4096.
   For tiny budgets (ρ = 0.01) the advantage disappears (1.16×, CI [0.96, 1.40]), because the 0.26 ms heap build is barely repaid by
   about 34 increments. The speed-up hardly grew from 64 to 1024 (13.3× to 14.0×), unlike what I predicted, because NumPy's
   `argmin` is vectorised and call overhead dominates. The ablation (pure-Python scan versus heap) shows the true data-structure effect:
   7×, 25×, 92×.
5. **Improvements (threshold allocator & debiased calibration).**
   - *Threshold allocator (`allocate_threshold`):* Vectorised parallel water-filling finds the optimal marginal cost cutoff theta via bisection and fills boundary ties in index order. At N=16384 on unthrottled hardware, it takes 14.9 ms vs 1407 ms for scan (94.4× speedup) and 23.1 ms for heap (1.55× speedup), completely avoiding the O(B) per-increment bottleneck.
   - *Calibration debiasing:* Pilot noise adds an expected sigma^2/P to the channel-power numerator; because the noise-variance denominator is also estimated, the ratio bias is more complex. First-order numerator correction and pooling shrink mean overspend from 9.92% to 1.70% at 20 pilots (fresh seeds 2000–2029).
   - *Safety-margin sweep:* A small 5% planning margin reduced observed over-budget cases under white noise from 24/30 to 0/30; under colored noise it fell from 26/30 to 6/30.
   - *Smoothed per-tone estimator (`smooth_k=5`):* Circular moving average over 5 neighbors of noise variance fixes the colored-noise spectral edge mismatch, beating pooled global on BOTH mean overspend (2.28% vs 3.30%) and over-budget fraction (24/30 vs 26/30).

## 2. One-minute demo

```bash
python -m pytest                                        # 538 passed (489 at ship; +49 post-ship tests)
python _tie_check.py                                    # 23 expected float artifacts
python run_improvements.py --large                      # debiasing, safety sweep, N=16384
python run_experiments.py --config configs/smoke.json   # ~2 s
```
- Inputs: `configs/smoke.json` (sizes, ρ candidates, Γ = 9.8 dB, bmax = 15, timing repeats).
- Seeds (smoke config): validation 100–104, test from 1000 (defined in `src/data.py`).
- Outputs: `results/smoke/` (CSV files and fig1–fig5). The final results are in `results/final/`.

## 3. Equation → code map

| Maths | Code |
|---|---|
| Δ_i(0) = Γ/g_i | `cost = gap / g` (baseline.py); `costs = (gap / g).tolist()` (modified.py) |
| skip tones at the cap | `np.where(bits < bmax, cost, np.inf)` / `heappop` when `bits[i] == bmax` |
| pick the cheapest, ties to the lowest index | `np.argmin(...)` / `heap[0]` with `(cost, i)` tuples |
| stop if Δ > remaining energy | `if step > remaining: break` / `if cost > remaining: break` |
| Δ_i(b+1) = 2Δ_i(b) | `cost[i] *= 2.0` / `heapreplace(heap, (cost * 2.0, i))` |
| e(b) = Γ/g (2^b − 1) (check) | `metrics.allocation_energy` |
| 95% CI of the speed-up | `metrics.geometric_speedup_ci95` (t-interval on paired log ratios) |

## 4. Likely questions and short answers

- **What does it optimise, and what do the parameters mean?** It maximises total bits under an energy budget. Γ is the SNR gap (how far a practical
  modulation and code is from capacity; 9.8 dB ≈ uncoded QAM at symbol-error rate 1e-7). bmax is the per-tone modulation cap. ρ is the energy per tone,
  with E_max = ρN.
- **Why is greedy optimal?** Each tone's marginal costs strictly increase, and you cannot buy bit k without bits 1…k−1. So the
  cheapest set of B increments is always the B globally cheapest affordable ones. If the next cheapest does not fit,
  nothing with B+1 bits fits. This **fails** with coupled tones (crosstalk), unequal bit steps, or another objective.
- **How did you show the baseline is correct?** With hand-computed cases, exhaustive search on 40 tiny random cases (same total bits and minimum
  energy), limits (zero budget, cap 0, saturation, empty input), and properties (feasibility, monotonicity in budget and in g, no input
  mutation). I also found the guide's example ([2,1] at E = 3) is infeasible, because it needs energy 4.
- **What exactly changed, and what does it cost?** Only the selection data structure. The extra cost is O(N) heap setup and O(N) memory for tuples.
  It loses when B (the total number of increments) is small compared with N.
- **How did you prevent unfair tuning or leakage?** ρ was chosen on validation seeds only, by a rule fixed beforehand. Test seeds were used only for the
  reported results. Both methods get identical g, budget, Γ and bmax, and the same timing harness, warm-up and repeats. There is no extra information.
- **Why a geometric mean?** Speed-ups are ratios, so averaging log ratios is symmetric, and pairing removes channel-to-channel variation.
  Each case is an independent channel, so the cases (not samples or tones) are the units for the CI.
- **What if I change the noise, size, seed or budget?** The allocation stays identical (it's the same algorithm). Smaller budgets (fewer bits)
  reduce the speed-up, to about 1× at ρ = 0.01 (0.87× on the cloud VM, so the sign depends on the machine). Larger N eventually increases it. Noise changes g and hence B, but not agreement.
- **Least convincing result?** The scaling claim. The speed-up is nearly flat from 64 to 1024, and timing comes from one laptop. Also, ρ = 0.01 has a CI that
  includes 1, and it was 0.87× on another machine, so I say "no reliable gain", not "faster" or "slower".
- **Where does the method fail?** With tiny budgets (speed). For both methods, planning on estimated g overspends the true energy (+9% with 20 pilots),
  because pilot noise adds energy to the estimated channel-power numerator, while the ratio also has denominator noise. The nonlinear loading rule can favor optimistic tone estimates; this is a model issue, not code correctness.
- **How did you fix the +9% calibration overspend?** With a first-order numerator correction that subtracts the expected pilot-noise power $\sigma^2/P$; this does not make the random CNR ratio exactly unbiased. Pooling the denominator across tones brings 20-pilot overspend down from 9.92% to 1.70%. A 5% safety margin eliminates violations completely under white noise (24/30 -> 0/30 over). Under colored noise (10 dB variation), the global pooled denominator misjudges band edges, so a smoothed per-tone moving average (`smooth_k=5`) fixes this, beating pooled on both mean overspend (2.28% vs 3.30%) and over-budget rate (24/30 vs 26/30). Combining smoothing with a 5% margin had 0/30 observed colored-noise overruns in that cohort (versus 6/30 for pooled debiasing).
- **Why not just always use the smoothed estimator?** Flat spectra give no benefit and add bias (e.g. at 2% margin under white noise, 15/30 over vs 13/30 pooled); use it when the noise spectrum is known to be shaped.
- **What is the threshold allocator and how does it scale at large N?** At N = 16384, even O(log N) heap selection performs ~78,000 priority queue operations. The threshold allocator (`allocate_threshold`) uses parallel water-filling, bisecting on log(theta) in ~30 vectorised NumPy passes and filling boundary ties in index order. At N = 16384 on unthrottled hardware it runs in 14.9 ms, beating heap (23.1 ms, 1.55×) and scan (1407 ms, 94.4×), bit-identical on all distinct-cost channels; on the degenerate all-ties boundary it actually matches the exact Fraction optimum (the float greedy can undershoot by 1 bit there).
- **Reproduce a figure from the submitted commit?** `git checkout v1.0-submission`, then
  `python run_experiments.py --config configs/final.json --figures-only` redraws from the committed CSVs. Without `--figures-only`
  it regenerates everything.
