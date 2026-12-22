# Conference-Standout Plan — eep55c36 discrete bit-loading

*Prepared: 2026-11-11. Source: local `research-ideator` report + two web
research agents (reviewer-standards survey complete; DMT-lit survey pending —
see §6). All items respect the hard constraints: no new dependencies
(numpy/matplotlib/pytest + stdlib only), frozen seeds (TEST 1000–1029,
FRESH 2000–2029; new disjoint cohorts are append-only), Windows toolchain,
no local LaTeX (grep/re-read verification; tectonic rebuild is a named step,
not a blocker).*

## 0. One-line framing (what the contribution actually is)

> **Vectorized threshold water-filling decouples DMT bit-loading runtime from
> the total-bit budget B (the dominant cost at N ≥ 4096, B ≈ 78k) *and* a
> debiased / pooled / smoothed channel-gain estimator plus a calibrated safety
> margin eliminates over-budget energy violations under colored noise.**

Everything below is sequenced to make *that* specific two-part contribution
defensible and citable — not to read as "three ways to run the same greedy."

## 1. Why it should stand out (reviewer-standards, from the web survey)

Four norms a DSP/comm reviewer in 2026 actually enforces, which the paper
currently under-serves:

1. **Benchmark disclosure.** "X× faster" needs median/geomean **plus** a CI,
   named HW/OS/libs, *and* clock/throttle/GC/warm-up disclosure, ideally
   ≥2 machines or a same-host paired baseline (Devriese/Eeckhout benchmarking
   checklist; Karmel et al. "Noisy Neighbors"). You have the paired-geomean
   CI (good) but a single "unthrottled laptop + one cloud-VM point" is the
   exact pattern that gets attacked. → fix with B-2 below.
2. **Operating-region, not a single number.** Replace the lone "94.4× at
   N=16384" headline with speedup *as a function of (N, B)* so the reader sees
   *where* the threshold allocator wins and where it doesn't. → B-1.
3. **Ablation rigor.** A "turn each component off" table (no-debias,
   no-margin, vectorize-only) separating "made it faster" from "what each
   piece buys." The margin×pilots×noise×estimator sweep is already 80% of
   this. → C-3.
4. **Reproducibility as a rigor signal.** A seeded, one-command-reproducible
   repo *with the exact-Fraction tie-check exposed as a public test* is the
   cheapest high-value artifact a systems/comm venue will reward. → C-4.

## 2. The "equivalence" claim, stated the way a reviewer accepts it

Do **not** claim global optimality. Claim *model-level equivalence within the
per-subcarrier gap model*, verified by exact-Fraction replay with all ties
accounted for (the 23 ±1-ulp boundary artifacts). The exact-rational replay is
**novel relative to venue norms** (it is not a cited DSP standard — it is a
strong *independent cross-check*), so lead with the analytic equivalence
argument and present the Fraction replay as the empirical proof that every
difference is localized to ±1 ulp and zero overbuys. State it in the
abstract/methodology, not buried. (Already started in P1 of the claim-honesty
pass.)

## 3. Prioritized execution sequence (in this order)

Rank = value/effort; each item is pinned to the files it reuses and its
verification command. All are append/thread-only — none shift the frozen
contract.

### Stage 1 — de-risk the two killer reviewer attacks (do these first)

**A1. Out-of-sample cohort for the 0/30 calibration headline (ideator R1).**
The 0/30 & 6/30 results sit on the *same* 30 seeds that motivated
`smooth_k=5` and the 5% margin — the #1 reviewer question ("isn't that
overfit?").
- Add `R2_SEEDS = range(3000, 3030)` to `src/data.py` (new, disjoint, allowed).
- Parameterise the `seeds` argument of `run_improvements.py:safety_margin_table`
  and add a `--oos` flag that re-runs the margin×pilots grid on 3000–3029 and
  prints a second `wilson_ci95` block.
- New test in `tests/test_threshold_and_debias.py` mirroring
  `test_smooth_margin_beats_pooled_margin_colored_noise` but iterating
  `R2_SEEDS`.
- Effort **S** (~15 lines). Verify: `python run_improvements.py --oos` asserts
  smooth+5% == 0/30 and pooled+5% == 6/30 (±2).
- Paper slot: §VII closing + §VIII ("confirmed on a third disjoint cohort used
  in no earlier design decision").

**A2. B/bmax sensitivity to close "decouples from B" (ideator R2).**
The decouple-claim rests on only two B values. A free, strong experiment:
- Thread a `rho × bmax` grid loop at N=16384 through
  `run_improvements.py:threshold_table` (reuse `median_time`,
  `allocate_threshold`, `make_loading_case`); add one figure panel to
  `src/figures.py`.
- Effort **S** (~10 lines + one panel). Verify: `python run_improvements.py
  --large` prints the grid; assert `max(t)/min(t) < 1.3` across it.
- Paper slot: §V.1 — replace "decouples runtime from B" with "measured <1.3×
  runtime variation over a 4× range of B and 4× range of bmax."

### Stage 2 — the two results that make it *cite*able

**B1. Closed-form crossover / deployment decision rule (ideator S1).**
Where in (N, B) space does threshold beat heap? Measured 0.76× @ N=1024 (heap
wins) vs 1.33× @ N=4096 (threshold wins).
- Add an `N × ρ` sweep with `geometric_speedup_ci95` in
  `run_improvements.py:threshold_table`; plot a 2-D heatmap (new fig) in
  `src/figures.py`.
- Effort **M** (~30 lines + one heatmap). Verify: `python run_improvements.py
  --large` prints the crossover table; `python run_experiments.py --config
  configs/final.json --figures-only` regenerates the fig.
- Paper slot: new §V.6 "Crossover Analysis and Deployment Decision Rule" +
  §X.1 hardware note ("use heap for N ≤ 2048 with B > 0.1N; threshold above").
- This directly satisfies reviewer-norm #2 (operating-region) and is the most
  citable new result.

**B1b. Measured gap-model validity: bits-achieved delta vs exact per-tone
  allocation (lit survey §6.3).** The lit survey found *no* published
  closed-form bound on bits lost by gap-greedy vs exact discrete allocation
  — so the project's own measured number is the novel contribution. Compute,
  for the FRESH_SEEDS channels, the total bits of (i) gap-greedy (existing)
  vs (ii) a brute-force exact per-tone optimum (reuse `brute_force` from
  `tests/test_allocation.py`, lifted into a `src/metrics.py` helper; numpy
  only, N=256 feasible) as a fraction of continuous water-filling capacity
  `Σ log2(1 + g_i·E_i)` (new `capacity_gap()` in `src/metrics.py`); report
  the % against capacity at Γ=9.8 dB and cite Suls 2019 as the
  directional anchor. Effort **M**. Verify: `python run_improvements.py`
  prints the table + one pytest assert (gap-greedy ≥ X% of capacity, delta
  vs exact finite and logged). Paper slot: §III one-paragraph "gap
  approximation validity" + a new small table.

**B2. Hardware-deployment note with a concrete latency estimate (ideator S2).**
- One quantitative table in §X.1: 30 bisection iters × 1 fused
  log2/floor/FMA chain per tone → ~30 pipelined DSP/FPGA cycles at N=16384
  (~30 ns @ 1 GHz), vs the heap's 78,000 × 14 serial ALU cycles (~1.1 µs min).
  Satisfies reviewer-norm #3 (hardware implications).
- Effort **S** (4-row table, ~15 lines, no code). Verify: manual arithmetic.

### Stage 3 — cheap robustness + presentation polish

**C1. Colored-noise ratio sweep 5/10/20 dB (ideator R3).** Thread `ratio`
through `colored_noise_var` in `run_improvements.py`; assert smooth+5% ≤ 2/30
at 20 dB or soften the claim to "10 dB stress case." Effort **S**.

**C2. Rename `fig9_algorithm_architecture.png` (ideator P3).** It actually
holds the rate-energy curve (`fig_rate_energy`). One `figures.json` key + one
`\includegraphics` path. Verify: `--figures-only` still succeeds. Effort **S**.

**C3. Reproducibility artifact (reviewer-norm #4).** The exact-Fraction
`_tie_check.py` is already a public test; keep it, add one README line, and
keep `run_all.cmd` as the one-command entry. No new deps. Effort **S**.

**C4. Two tex hygiene items (from the ideator, already partially done):**
journal-header fix ✅, fig10 caption de-conflation ✅. Remaining: tectonic
rebuild (named step, WARN not blocker) + a one-sentence softening of the
0/30 "completely eliminates" line to "reduces over-budget fraction 6/30 →
0/30 on both fresh and OOS cohorts; 95% CI [0%, 11.4%]" (pre-empts
reviewer-Q5).

## 4. The top-5 questions the paper will get (and which item answers each)

1. "0/30 is on the same seeds you designed `smooth_k=5`/5% — isn't it
   overfit?" → **A1**.
2. "'Decouples from B' shows only two B values." → **A2**.
3. "Where exactly does threshold beat heap? Give a decision rule." → **B1**.
4. "Your colored model is one synthetic 10 dB spectrum; what about 20 dB / RFI
   spikes?" → **C1** + §X.3 limitations.
5. "The 0/30 CI reaches 11.4% (≈ the 6/30 CI). Why 'complete elimination'?" →
   soften to a reduction claim + move weight to mean-overspend
   (3.30% → 0.00%) and the CI-free B1 crossover. → **C4**.

## 5. Ranked top-3 to do first (value/effort)

| # | Item | Why first | Effort |
|---|------|-----------|--------|
| 1 | **A1** OOS cohort 3000–3029 | kills the #1 reviewer attack, cheapest | S |
| 2 | **B1** crossover decision rule | the most citable new result | M |
| 3 | **A2** B/bmax sensitivity | free strong support for the headline claim, same `--large` block as B1 | S |

(C1, C2, C3, C4 are follow-on polish; B2 slots into the B1 hardware
subsection.)

## 6. Novelty positioning / Related Work (from the DMT-literature agent)

**Method note:** survey ran via OpenAlex/Crossref metadata + retrieved
abstracts (WebSearch degraded in that session). Every claim below is tagged
**[AV]** = abstract verified, **[MO]** = metadata only (pull full text before
citing). Citation counts are OpenAlex `cited_by_count` at survey time.

### 6.1 The defensible delta (bottom line)

The threshold-bisection *idea* is pre-empted **in continuous form** (Kulkarni
2005; Ling 2013, §6.2). What is open in the retrievable literature: a
**discrete gap-DMT** allocator (e(b)=Γ/g·(2^b−1)) whose runtime is
decoupled from total bits B, run against vectorized-scan and heap baselines,
with **CE-debiased (σ²/P removed, pooled/smoothed variance) SNR input and
measured safety margins** — that exact combo does not appear in 2019–2026
discrete-DMT or fast-allocator work (the GPU/DL wave targets *continuous*
NOMA/multiuser allocation, not DMT loading). State this delta in §II and
position against the lineage below.

### 6.2 Must-cite anchors (Related Work, §II)

| Cite | Venue/Year | Use it for | Tag |
|---|---|---|---|
| J. C. Fang (Campello), "Optimal discrete bit loading for multicarrier modulation," ISIT 1998 — doi 10.1109/isit.1998.708791 (~256 cites) | optimality conditions; greedy satisfies them under the gap model | [AV-adjacent; metadata] |
| J. C. Fang (Campello), "Practical bit loading for DMT," ICC 1999 — doi 10.1109/icc.1999.765384 (~292) | "fast algorithms efficiently implemented in practice" — the baseline everyone reproduces | [AV] |
| Kulkarni, Adlakha, Srivastava, "Subcarrier allocation and bit loading for OFDMA," IEEE TMC 2005 — doi 10.1109/tmc.2005.90 (~138) | **closest bisection-on-dual prior art** (outer λ + inner μ_k bisections, O(N·K) sweeps not scaling with total rate). Continuous OFDMA, interference setting — *your discrete B-decoupled form is not in it; say so explicitly* | [AV] |
| Ling, Wu, Wen, Pan, Luo, "Fast and efficient parallel-shift water-filling…," IET Comms 2013 — doi 10.1049/iet-com.2012.0481 | removes the water-level search entirely (one adjusted pass); O(N·iters) water-filling is known for continuous power — your delta is *discrete* | [AV] |
| Chen & Chen, "Fast subcarrier, bit and power allocation…," IEEE TVT 2008 — doi 10.1109/TVT.2007.907029; Lee, IEICE 2006 (Lagrangian); Piazzo, EL 1999; Kourtis, EL 1999 | the crowded Lagrangian-fast-allocation niche (1999–2008) — show you read it; none is a vectorized *discrete threshold* DMT allocator | [AV / MO] |

### 6.3 Gap-approximation validity (§III paragraph)

- Gap form is the *standard working model* practical allocators use:
  Campello ICC'99 **[AV]**; García-Armada, "SNR gap approximation for
  M-PSK bit loading," IEEE TWC 2006 — doi 10.1109/twc.2006.1576527 (~84)
  **[AV]**.
- The model has measurable, correctable error: Suls, Verdyck, Moonen,
  Moeneclaey, "Modified SNR Gap Approximation for LDPC-Coded Multicarrier
  Systems," IEEE Access 2019 — doi 10.1109/access.2019.2962266 **[AV]**
  (ready-made comparison hook: Γ≈9.8 dB *uncoded* vs their modified gap).
  **Exact dB loss numbers are in the full text — pull before quoting.**
- Few-bits-per-tone is where the gap model is worst: Che & Shieh, "Squeezing
  out the last few bits… entropy loading," Optics Express 2019 —
  doi 10.1364/oe.27.009321 **[MO]**.
- Bisection-on-slope is the *standard* optimal discrete-allocation frame:
  Riskin, "Optimal bit allocation via the generalized BFOS algorithm,"
  IEEE TIT 1991 (~192) **[MO]** — a reviewer will expect the λ-domain
  framing; §5's KKT/bisection already fits it.
- No closed-form "bits lost by gap-greedy vs exact discrete allocation"
  bound found → the project's own measured bits-achieved delta vs
  brute-force exact per-tone allocation is the **novel quantitative
  contribution** (this is the S3 capacity-gap item from the earlier
  roadmap — the lit survey confirms it's the right move).
- **Do NOT cite** the "gapless loading / Wicke" line: could not be confirmed
  in any open metadata source — verify manually in IEEE Xplore first.

### 6.4 CE-debiasing positioning (§VI)

- Context: Cui & Tellambura, "Power delay profile and noise variance
  estimation for OFDM," IEEE CL 2006 — doi 10.1109/lcomm.2006.1576558
  (~94) **[MO]** (pilot-estimated noise feeding adaptive loading).
- Cost of bad SNR estimates: Wyglinski, Labeau, Kabal, GLOBECOM 2004 —
  doi 10.1109/glocom.2004.1379086 **[MO]**; Karabulut, "Rate Loss Due to
  Quantized SNR Estimates in Adaptive Bit Loading," WPC 2012 —
  doi 10.1007/s11277-012-0662-y **[MO]**; Guerrini et al., ISPLC 2007
  **[MO]**; Rey et al., IEEE TSP 2005 (~97) **[MO]** (imperfect-CSI
  robustness stream).
- **The pooled/smoothed noise-variance denominator itself: no named paper
  found.** Frame it as a *new practical estimator* and validate against the
  Wyglinski/Karabulut error-vs-loss results. **Before any "first published"
  wording, check ITU-T G.993.5/G.994 quiet-tone noise measurement procedures
  by hand** — the standards may already do pooling in practice.

### 6.5 What is crowded (2019–2026) — so those claims don't overreach

- Wireline "loading" now = DSM + vectoring/FEXT (Bai 2020 COMST survey
  doi 10.1109/comst.2020.3033748 **[AV]**; Zhang & Zhang 2020 IEEE Access
  FEXT survey **[AV]**; Verdyck & Lanneer 2019 full-duplex DSL DSM
  doi 10.1109/ACCESS.2019.2926616 **[AV]**). Pure DMT bit-loading
  *algorithmics* is comparatively quiet.
- Learned allocation = MIMO-cellular DRL (Meng & Chen, IEEE TWC 2020, ~305
  **[AV]**); hardware = continuous NOMA/multiuser GPU (Mokdad 2019
  **[MO]**; Manglayev 2019 **[MO]**). Joint allocation-precoding (Majumder
  2021 **[MO]**). None makes discrete DMT bit-loading the central object →
  the open niche, as long as we *don't* claim anything on the DL/GPU side.
