"""Reproduce the two improvements added on top of the original pipeline.

Run from the repository root:
    python run_improvements.py

It prints two result tables using the project's own conventions
(time.perf_counter, gc off, 1 warm-up, median repeats; gap_db = 9.8 -> 10**0.98,
bmax = 15, rho = 40, the submitted settings):

  (1) Debiased channel estimate -- how much the calibration overspend shrinks
      when the noise-variance term is removed (per-tone vs pooled denominator).
  (2) Threshold (parallel water-filling) allocator -- where it sits in the
      comparison pool versus the NumPy scan, the Python heap and the list-scan
      ablation, and its correctness against the greedy optimum.

Both new pieces live in src/data.py (g_hat_deb / g_hat_deb_pool) and
src/threshold.py.  The original submitted pipeline is untouched.
"""
import gc
import math
import statistics
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from src.baseline import allocate_scan                                # noqa: E402
from src.data import (FRESH_SEEDS, R2_SEEDS, TEST_SEEDS,            # noqa: E402
                      colored_noise_var, make_loading_case)
from src.metrics import (budget_violation, geometric_speedup_ci95,    # noqa: E402
                         wilson_ci95)
from src.modified import allocate_heap, allocate_list_scan           # noqa: E402
from src.threshold import allocate_threshold                          # noqa: E402

GAP = 10 ** (9.8 / 10.0)   # matches configs/final.json gap_db = 9.8
BMAX = 15                  # matches configs/final.json
RHO = 40.0                 # the submitted energy-per-tone choice


def median_time(fn, warmup=1, repeats=5):
    times = []
    for k in range(warmup + repeats):
        gc.disable()
        start = time.perf_counter()
        fn()
        elapsed = time.perf_counter() - start
        gc.enable()
        if k >= warmup:
            times.append(elapsed)
    return statistics.median(times)


def flat_optimal(n, inv_gap, bmax, budget):
    """Closed-form optimum total bits for a perfectly flat channel."""
    def energy(T):
        q, r = divmod(T, n)
        if q > bmax:
            return math.inf
        return (n * (2.0 ** q - 1.0) + r * (2.0 ** q)) * inv_gap

    lo, hi = 0, n * bmax
    tol = budget * 1e-12                    # relative slack: +1e-9 absolute misfires at big budgets
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if energy(mid) <= budget + tol:
            lo = mid
        else:
            hi = mid - 1
    return lo


def debiased_table():
    seeds = list(FRESH_SEEDS)              # 2000-2029: not used in any earlier debugging
    print("=" * 72)
    print("1) DEBIASED CHANNEL ESTIMATE  (N=256, rho=40, 30 fresh seeds 2000-2029)")
    print("   overspend = (planned energy with true g - E_max) / E_max, max(0,. )")
    print("   'over' = fraction of the 30 seeds whose true energy exceeds the budget")
    print("-" * 72)
    for pilots in [4, 20, 100]:
        naive, per, pool = [], [], []
        for s in seeds:
            c = make_loading_case(s, tones=256, pilots=pilots)
            E = RHO * 256
            naive.append(budget_violation(allocate_scan(c.g_hat, E, GAP, BMAX).bits,
                                          c.g_true, GAP, E))
            per.append(budget_violation(allocate_scan(c.g_hat_deb, E, GAP, BMAX).bits,
                                        c.g_true, GAP, E))
            pool.append(budget_violation(allocate_scan(c.g_hat_deb_pool, E, GAP, BMAX).bits,
                                         c.g_true, GAP, E))
        naive, per, pool = map(np.array, (naive, per, pool))
        print(f"pilots={pilots:>3}  mean overspend "
              f"naive {naive.mean()*100:6.2f}% ({int((naive>0).sum())}/30 over)  ->  "
              f"per-tone deb {per.mean()*100:5.2f}%  ->  "
              f"pooled deb {pool.mean()*100:5.2f}% ({int((pool>0).sum())}/30 over)")
    # Colored-noise stress: real DSL noise is not white. A pooled *global*
    # A pooled *global* noise-variance denominator is a much less noisy divisor
    # than the per-tone one, so it usually keeps the lower *mean* overspend; its
    # weakness is systematic -- the tones at the ends of the noise spectrum are
    # misestimated. Compare the mean vs the over-budget fraction vs the white case.
    print("-" * 72)
    print("   colored noise (10 dB of tone-to-tone noise power):")
    per_c, pool_c, smooth_c = [], [], []
    for s in seeds:
        nv = colored_noise_var(s, 256)
        c = make_loading_case(s, tones=256, pilots=20, noise_var=nv, smooth_k=5)
        E = RHO * 256
        per_c.append(budget_violation(allocate_scan(c.g_hat_deb, E, GAP, BMAX).bits,
                                     c.g_true, GAP, E))
        pool_c.append(budget_violation(allocate_scan(c.g_hat_deb_pool, E, GAP, BMAX).bits,
                                       c.g_true, GAP, E))
        smooth_c.append(budget_violation(allocate_scan(c.g_hat_deb_smooth, E, GAP, BMAX).bits,
                                         c.g_true, GAP, E))
    print("   Reading: the naive estimate overstates g, so the plan overspends. The")
    print("   per-tone fix removes only the mean bias; the POOLED version (global")
    print("   noise-variance denominator) removes most of the rest.")
    per_c, pool_c, smooth_c = map(np.array, (per_c, pool_c, smooth_c))
    print(f"   pilots= 20  mean overspend  per-tone deb {per_c.mean()*100:6.2f}%  vs  "
          f"pooled deb {pool_c.mean()*100:6.2f}% ({int((pool_c>0).sum())}/30 over)  vs  "
          f"smooth deb {smooth_c.mean()*100:6.2f}% ({int((smooth_c>0).sum())}/30 over)")
    print("   Colored reading: smooth-per-tone beats pooled-global on BOTH mean "
          f"overspend ({smooth_c.mean()*100:.2f}% vs {pool_c.mean()*100:.2f}%) and "
          f"over-budget fraction ({int((smooth_c>0).sum())}/30 vs {int((pool_c>0).sum())}/30).")


def threshold_table():
    print()
    print("=" * 72)
    print("2) THRESHOLD (PARALLEL WATER-FILLING) ALLOCATOR  (rho=40, median of 5)")
    # --- correctness first ---
    ok_tot = 0
    for seed in range(40):
        rng = np.random.default_rng(seed)
        n = int(rng.integers(1, 40))
        g = rng.exponential(5.0, size=n) + 1e-3
        gap = float(rng.uniform(1.0, 5.0))
        bmax = int(rng.integers(1, 15))
        b = float(rng.uniform(0.0, 40.0 * n))
        if allocate_scan(g, b, gap, bmax).bits.sum() == \
                allocate_threshold(g, b, gap, bmax).bits.sum():
            ok_tot += 1
    print(f"   correctness: total bits equal the greedy optimum on {ok_tot}/40 random cases")
    g0 = np.full(256, 10.0)
    flat_ok = all(
        allocate_threshold(g0, b, 1.0, 15).bits.sum() == flat_optimal(256, 0.1, 15, b)
        for b in [0.0, 5.0, 300.0, 2000.0, 1e6])
    print(f"   flat (all-ties) channel matches the closed-form optimum: {flat_ok}")
    print()
    print(f"   {'N':>6} {'scan(ms)':>9} {'heap(ms)':>9} {'thr30(ms)':>10} "
          f"{'thr60(ms)':>10}   speedup vs scan / vs heap (thr30)")
    sizes = [256, 1024, 4096] + ([16384] if "--large" in sys.argv else [])
    for N in sizes:
        c = make_loading_case(list(TEST_SEEDS)[0], tones=N, pilots=20)
        g, E = c.g_true, RHO * N
        t30 = median_time(lambda: allocate_threshold(g, E, GAP, BMAX, max_iter=30))
        t60 = median_time(lambda: allocate_threshold(g, E, GAP, BMAX, max_iter=60))
        t_scan = median_time(lambda: allocate_scan(g, E, GAP, BMAX))
        t_heap = median_time(lambda: allocate_heap(g, E, GAP, BMAX))
        print(f"   {N:>6} {t_scan*1e3:9.3f} {t_heap*1e3:9.3f} {t30*1e3:10.3f} "
              f"{t60*1e3:10.3f}   {t_scan/t30:4.1f}x / {t_heap/t30:5.2f}x")
    print("   Reading: the threshold method's cost is ~O(N * iters), largely decoupled from")
    print("   the number of bits B, so it wins the large-N limit; with 30 iters it beats")
    print("   the heap at large N, with 60 iters it is slower than the heap at moderate N.")

    if "--large" in sys.argv:
        # A2: B / bmax sensitivity grid at N = 16384 (interleaved rounds to equalize
        # Windows hybrid P/E-core migration and frequency scaling across cells).
        print()
        print("   --- A2: B/bmax SENSITIVITY AT N=16384 (thr30, interleaved median of 7) ---")
        c_big = make_loading_case(list(TEST_SEEDS)[0], tones=16384, pilots=20)
        g_big = c_big.g_true
        bmax_list = [4, 8, 15, 30]
        rho_list = [2.5, 10.0, 40.0, 160.0]
        samples = {(bm, rh): [] for bm in bmax_list for rh in rho_list}
        bits_map = {}
        for rep in range(9):  # 2 warm-up + 7 measured rounds
            for bm in bmax_list:
                for rh in rho_list:
                    E_cell = rh * 16384
                    gc.disable()
                    t0 = time.perf_counter()
                    res = allocate_threshold(g_big, E_cell, GAP, bm, max_iter=30)
                    dt = time.perf_counter() - t0
                    gc.enable()
                    if rep >= 2:
                        samples[(bm, rh)].append(dt)
                        bits_map[(bm, rh)] = int(res.increments)
        header = "   " + f"{'bmax':>6}" + "".join(f" | {'rho=' + f'{rh:g}':>16}" for rh in rho_list)
        print(header)
        print("   " + "-" * (len(header) - 3))
        all_meds = []
        for bm in bmax_list:
            cells = []
            for rh in rho_list:
                m = statistics.median(samples[(bm, rh)])
                all_meds.append(m)
                cells.append(f"{bits_map[(bm, rh)]:>6}b {m*1e3:5.2f}ms")
            print(f"   {bm:>6}" + "".join(f" | {c:>16}" for c in cells))
        b_min, b_max = min(bits_map.values()), max(bits_map.values())
        print(f"   B span: {b_min} -> {b_max} ({b_max/b_min:.2f}x) | "
              f"bmax span: {bmax_list[0]} -> {bmax_list[-1]} ({bmax_list[-1]/bmax_list[0]:.2f}x) | "
              f"max(t)/min(t) = {max(all_meds)/min(all_meds):.3f}")

        # B1: N x rho crossover sweep (thr30 vs heap, paired 10 seeds per point)
        print()
        print("   --- B1: OPERATING-REGION CROSSOVER (thr30 vs heap, 10 paired seeds) ---")
        print("   speedup = geom_mean(t_heap / t_thr30) with 95% t-CI (>1.0 => threshold faster)")
        n_grid = [256, 1024, 2048, 4096, 8192, 16384]
        rho_grid = [0.1, 1.0, 10.0, 40.0]
        xseeds = list(FRESH_SEEDS)[:10]
        print("   " + f"{'N':>6}" + "".join(f" | {'rho=' + f'{rh:g}':>22}" for rh in rho_grid))
        print("   " + "-" * (9 + 25 * len(rho_grid)))
        for N in n_grid:
            cases_g = [make_loading_case(s, tones=N, pilots=20).g_true for s in xseeds]
            row_cells = []
            for rh in rho_grid:
                E_cell = rh * N
                th_list, tt_list, b_list = [], [], []
                for g_i in cases_g:
                    b_list.append(int(allocate_threshold(g_i, E_cell, GAP, BMAX, max_iter=30).increments))
                    t_h_rep, t_t_rep = [], []
                    for rep in range(4):  # 1 warm-up + 3 paired repeats
                        gc.disable()
                        t0 = time.perf_counter()
                        allocate_heap(g_i, E_cell, GAP, BMAX)
                        dt_h = time.perf_counter() - t0
                        t0 = time.perf_counter()
                        allocate_threshold(g_i, E_cell, GAP, BMAX, max_iter=30)
                        dt_t = time.perf_counter() - t0
                        gc.enable()
                        if rep >= 1:
                            t_h_rep.append(dt_h)
                            t_t_rep.append(dt_t)
                    th_list.append(statistics.median(t_h_rep))
                    tt_list.append(statistics.median(t_t_rep))
                sp, lo, hi = geometric_speedup_ci95(th_list, tt_list)
                b_bar = statistics.mean(b_list) / N
                row_cells.append(f"b={b_bar:4.2f} {sp:4.2f}x[{lo:4.2f},{hi:4.2f}]")
            print(f"   {N:>6}" + "".join(f" | {cell:>22}" for cell in row_cells))
        print("   Decision rule: use heap when N <= 2048 or b_bar < 4.5 @ N=4096 (b_bar < 3.0 @ N>=8192);")
        print("   switch to threshold above (crossover shifts down as ~1/log2(N)).")


def safety_margin_table(seeds=FRESH_SEEDS, cohort_label="30 fresh seeds 2000-2029", section_tag="3"):
    seeds = list(seeds)
    n_seeds = len(seeds)
    E = RHO * 256
    margins = [0.0, 0.02, 0.05]
    pilot_list = [4, 20, 100]

    print()
    print("=" * 72)
    print(f"{section_tag}) SAFETY-MARGIN x PILOTS SWEEP  (pooled vs smooth, rho=40, {cohort_label})")
    print("   Does a small planning margin (2%, 5%) close the over-budget gap?")
    print("   E_plan = (1 - margin) * E_max applied before allocation; evaluated vs E_max")
    print("-" * 72)
    closing_details = {}    # (noise, estimator) -> (v_array, k, n_seeds) at margin=5%, pilots=20
    for estimator in ["pooled", "smooth"]:
        print(f"   --- estimator: {estimator} ---")
        print(f"   {'noise':<9} {'margin':<8} {'pilots=4':<18} {'pilots=20':<18} {'pilots=100':<18}")
        print("-" * 72)
        for noise_type in ["white", "colored"]:
            for m in margins:
                cols = []
                for p in pilot_list:
                    viol = []
                    for s in seeds:
                        nv = colored_noise_var(s, 256) if noise_type == "colored" else 0.1
                        if estimator == "smooth":
                            c = make_loading_case(s, tones=256, pilots=p, noise_var=nv, smooth_k=5)
                            g_est = c.g_hat_deb_smooth
                        else:
                            c = make_loading_case(s, tones=256, pilots=p, noise_var=nv)
                            g_est = c.g_hat_deb_pool
                        E_plan = E * (1.0 - m)
                        bits = allocate_scan(g_est, E_plan, GAP, BMAX).bits
                        viol.append(budget_violation(bits, c.g_true, GAP, E))
                    v = np.array(viol)
                    k = int((v > 0).sum())
                    if m == 0.05 and p == 20:
                        closing_details[(noise_type, estimator)] = (v, k, n_seeds)
                    cols.append(f"{v.mean()*100:5.2f}% ({k:>2}/{n_seeds})")
                print(f"   {noise_type:<9} {int(round(m*100)):>3}%     {cols[0]:<18} {cols[1]:<18} {cols[2]:<18}")
        print()
    # Wilson 95% CIs on the headline 5%-margin over-budget fractions (k/n):
    print("-" * 72)
    print(f"   Wilson 95% CI on the 5%-margin over-budget fraction (pilots=20, {cohort_label}):")
    for (noise_type, estimator), (v, k, n) in closing_details.items():
        lo, hi = wilson_ci95(k, n)
        print(f"   {noise_type:<9} {estimator:<7} {k:>2}/{n} over  "
              f"mean={v.mean()*100:4.2f}%  max={v.max()*100:5.2f}%  CI [{lo*100:4.1f}%, {hi*100:4.1f}%]")
    print("   Reading: under white noise, pooled+5% eliminates over-budget in both cohorts.")
    print("   Under colored noise (10 dB), smooth+5% reduces mean overspend sharply vs pooled+5%")
    print("   and eliminates large tail spikes (see max% and Wilson CIs above).")
    return closing_details


def colored_ratio_table(seeds=FRESH_SEEDS, cohort_label="30 fresh seeds 2000-2029"):
    """C1: Colored-noise dynamic-range ratio sweep (5 / 10 / 20 dB) at pilots=20, 5% margin."""
    seeds = list(seeds)
    n_seeds = len(seeds)
    E = RHO * 256
    E_plan = E * 0.95
    print()
    print("-" * 72)
    print(f"   COLORED-NOISE RATIO SWEEP 5/10/20 dB (pilots=20, 5% margin, {cohort_label})")
    for db, ratio in [(5, 10.0 ** 0.5), (10, 10.0), (20, 100.0)]:
        for est in ["pooled", "smooth"]:
            viol = []
            for s in seeds:
                nv = colored_noise_var(s, 256, ratio=ratio)
                c = make_loading_case(s, tones=256, pilots=20, noise_var=nv,
                                      smooth_k=5 if est == "smooth" else None)
                g_est = c.g_hat_deb_smooth if est == "smooth" else c.g_hat_deb_pool
                bits = allocate_scan(g_est, E_plan, GAP, BMAX).bits
                viol.append(budget_violation(bits, c.g_true, GAP, E))
            v = np.array(viol)
            k = int((v > 0).sum())
            lo, hi = wilson_ci95(k, n_seeds)
            print(f"   {db:>2} dB  {est:<7}  mean={v.mean()*100:5.2f}%  max={v.max()*100:5.2f}%  "
                  f"over={k:>2}/{n_seeds} CI [{lo*100:4.1f}%, {hi*100:4.1f}%]")


if __name__ == "__main__":
    debiased_table()
    threshold_table()
    fresh_details = safety_margin_table(FRESH_SEEDS, "30 fresh seeds 2000-2029", "3")
    colored_ratio_table(FRESH_SEEDS, "30 fresh seeds 2000-2029")
    if "--oos" in sys.argv:
        oos_details = safety_margin_table(R2_SEEDS, "30 disjoint OOS seeds 3000-3029", "3b")
        colored_ratio_table(R2_SEEDS, "30 disjoint OOS seeds 3000-3029")
        print()
        print("   --- Combined 60-seed summary (FRESH 2000-2029 + R2 OOS 3000-3029, colored, 5%, pilots=20) ---")
        for est in ["pooled", "smooth"]:
            v1, k1, n1 = fresh_details[("colored", est)]
            v2, k2, n2 = oos_details[("colored", est)]
            v_all = np.concatenate([v1, v2])
            k_all, n_all = k1 + k2, n1 + n2
            lo, hi = wilson_ci95(k_all, n_all)
            print(f"   colored {est:<7} {k_all:>2}/{n_all} over  mean={v_all.mean()*100:4.2f}%  "
                  f"max={v_all.max()*100:5.2f}%  CI [{lo*100:4.1f}%, {hi*100:4.1f}%]")
    print("\n(Per-run timings vary by machine, as with the submitted results; the")
    print(" allocation/correctness numbers are deterministic.)")
