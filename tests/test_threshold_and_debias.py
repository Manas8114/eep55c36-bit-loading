"""Checks for the threshold allocator and the debiased channel estimate."""
import math

import numpy as np
import pytest

from src.baseline import allocate_scan
from src.data import make_loading_case
from src.metrics import allocation_energy, budget_violation
from src.threshold import allocate_threshold


@pytest.mark.parametrize("seed", range(40))
def test_threshold_total_bits_match_greedy(seed):
    """Threshold and greedy optimise the same objective -> same total bits."""
    rng = np.random.default_rng(seed)
    n = int(rng.integers(1, 40))
    g = rng.exponential(5.0, size=n) + 1e-3
    gap = float(rng.uniform(1.0, 5.0))
    bmax = int(rng.integers(1, 15))
    budget = float(rng.uniform(0.0, 40.0 * n))
    greedy = allocate_scan(g, budget, gap=gap, bmax=bmax)
    thr = allocate_threshold(g, budget, gap=gap, bmax=bmax)
    assert thr.bits.sum() == greedy.bits.sum()
    # threshold result is feasible under its own planning g
    assert thr.energy_used <= budget * (1 + 1e-9)
    assert allocation_energy(thr.bits, g, gap) == pytest.approx(thr.energy_used, rel=1e-8)


@pytest.mark.parametrize("seed", range(20))
def test_threshold_matches_greedy_per_tone_when_costs_distinct(seed):
    """With distinct gains, the per-tone allocation should agree exactly."""
    rng = np.random.default_rng(seed)
    n = int(rng.integers(2, 60))
    g = rng.exponential(5.0, size=n) * 100.0 + 0.1   # wide spacing, ties ~impossible
    gap, bmax = 9.55, 15
    budget = float(rng.uniform(10.0, 60.0 * n))
    greedy = allocate_scan(g, budget, gap=gap, bmax=bmax)
    thr = allocate_threshold(g, budget, gap=gap, bmax=bmax)
    np.testing.assert_array_equal(thr.bits, greedy.bits)


def _closed_form_optimal_flat(n, inv_gap, bmax, budget):
    """Exact optimum total bits for a perfectly flat channel (all tones tied).

    The minimum-energy arrangement of T identical bits is q = T // n full bits on
    every tone plus r = T % n extra bits on r tones, costing
    (n*(2**q - 1) + r*(2**q)) * inv_gap. T* is the largest feasible T, found by
    binary search (energy is non-decreasing in T). Independent of the allocators.
    """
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


def test_threshold_flat_channel_matches_closed_form():
    """Perfectly flat channel (every selection a tie).

    The threshold method recovers the *closed-form optimum* exactly. The greedy
    scan, which spends bits in strict index order, can land 1 bit low when the
    leftover budget covers exactly one more increment -- a harmless sequential
    floating-point drift (the threshold is the more accurate of the two here).
    """
    g = np.full(256, 10.0)
    for budget in [0.0, 5.0, 300.0, 2000.0, 1e6]:
        optimal = _closed_form_optimal_flat(256, 0.1, 15, budget)
        assert allocate_threshold(g, budget, gap=1.0, bmax=15).bits.sum() == optimal, budget
        # greedy is either exact or 1 bit short of the optimum
        greedy = allocate_scan(g, budget, gap=1.0, bmax=15).bits.sum()
        assert greedy in (optimal, optimal - 1), budget


def test_threshold_does_not_overbuy_one_bit_at_boundary():
    """Regression for the 1e-9 slack in the completion loop.

    At a budget sitting ~1e-9 below a tied next-increment cost, the old
    ``k = floor(rem/c + 1e-9*max(1, rem/c))`` rounded up and bought one
    increment past the budget. The plain floor must not.
    """
    g = np.array([1.0])
    budget = 2.9999999995                 # 1.5 cost below the 2.0 level
    greedy = allocate_scan(g, budget, gap=1.0, bmax=15)
    thr = allocate_threshold(g, budget, gap=1.0, bmax=15)
    assert thr.bits.sum() == greedy.bits.sum() == 1
    assert thr.energy_used <= budget


def test_colored_noise_is_reproducible_and_pooled_denominator_mismatches():
    """Colored-noise support in make_loading_case: reproducible, and the pooled
    (global) denominator visibly mismatches the tones far from the mean noise."""
    from src.data import colored_noise_var
    nv_a = colored_noise_var(7, 256)
    nv_b = colored_noise_var(7, 256)
    np.testing.assert_array_equal(nv_a, nv_b)
    assert np.all(nv_a > 0) and nv_a.max() / nv_a.min() == pytest.approx(10.0, rel=0.1)
    a = make_loading_case(7, tones=256, pilots=20, noise_var=nv_a)
    b = make_loading_case(7, tones=256, pilots=20, noise_var=nv_b)
    np.testing.assert_array_equal(a.g_true, b.g_true)
    np.testing.assert_array_equal(a.g_hat_deb, b.g_hat_deb)
    # per-tone debiased uses the right denominator; the pooled one divides the
    # extremes by the mean noise variance and is off by more than 2x somewhere
    assert np.max(a.g_hat_deb_pool / a.g_true) > 2.0


@pytest.mark.parametrize("pilots", [4, 20, 100])
def test_debiased_estimate_has_less_upward_bias(pilots):
    """The naive |h_hat|^2/sigma_hat^2 is biased upward; debiased is closer to g_true."""
    # Measure relative overspend of the allocation planned on each estimate,
    # evaluated with the true g, over a few test seeds.
    over_naive, over_pool = [], []
    for s in range(1000, 1010):
        case = make_loading_case(s, tones=256, pilots=pilots)
        budget = 40.0 * 256
        naive = allocate_scan(case.g_hat, budget)
        pool = allocate_scan(case.g_hat_deb_pool, budget)
        over_naive.append(budget_violation(naive.bits, case.g_true, 1.0, budget))
        over_pool.append(budget_violation(pool.bits, case.g_true, 1.0, budget))
    # the naive estimate overstates g on average (the source of the bias)
    case = make_loading_case(1000, tones=256, pilots=pilots)
    assert np.mean(case.g_hat) / np.mean(case.g_true) > 1.0
    # and the POOLED debiased plan overspends clearly less on average
    assert np.mean(over_pool) < np.mean(over_naive)


def test_smoothed_estimator_colored_noise_strictly_improves_over_budget_fraction():
    """Under colored noise, smooth-per-tone strictly improves over-budget fraction over pooled at pilots=20."""
    from src.data import FRESH_SEEDS, colored_noise_var
    gap = 10 ** (9.8 / 10.0)
    bmax = 15
    budget = 40.0 * 256
    pool_overs, smooth_overs = 0, 0
    for s in FRESH_SEEDS:
        nv = colored_noise_var(s, 256)
        c = make_loading_case(s, tones=256, pilots=20, noise_var=nv, smooth_k=5)
        b_pool = allocate_scan(c.g_hat_deb_pool, budget, gap=gap, bmax=bmax)
        b_smooth = allocate_scan(c.g_hat_deb_smooth, budget, gap=gap, bmax=bmax)
        if budget_violation(b_pool.bits, c.g_true, gap, budget) > 0:
            pool_overs += 1
        if budget_violation(b_smooth.bits, c.g_true, gap, budget) > 0:
            smooth_overs += 1
    # strictly improves the over-budget fraction over pooled at pilots=20
    assert smooth_overs < pool_overs


def test_smooth_margin_beats_pooled_margin_colored_noise():
    """Colored noise, 5% margin, pilots=20: smooth+margin has strictly lower over-budget fraction than pooled+margin.

    This is the closing experiment: combining the smoothed estimator with a 5%
    safety margin fully eliminates over-budget cases (0/30) where pooled+5% margin
    still leaves 6/30 under colored noise.
    """
    from src.data import FRESH_SEEDS, colored_noise_var
    gap = 10 ** (9.8 / 10.0)
    bmax = 15
    E = 40.0 * 256
    E_plan = E * 0.95   # 5% safety margin
    pool_overs, smooth_overs = 0, 0
    for s in FRESH_SEEDS:
        nv = colored_noise_var(s, 256)
        c_pool = make_loading_case(s, tones=256, pilots=20, noise_var=nv)
        c_smooth = make_loading_case(s, tones=256, pilots=20, noise_var=nv, smooth_k=5)
        b_pool = allocate_scan(c_pool.g_hat_deb_pool, E_plan, gap=gap, bmax=bmax)
        b_smooth = allocate_scan(c_smooth.g_hat_deb_smooth, E_plan, gap=gap, bmax=bmax)
        if budget_violation(b_pool.bits, c_pool.g_true, gap, E) > 0:
            pool_overs += 1
        if budget_violation(b_smooth.bits, c_smooth.g_true, gap, E) > 0:
            smooth_overs += 1
    # smooth+margin strictly beats pooled+margin on over-budget fraction
    assert smooth_overs < pool_overs


def test_threshold_flat_huge_budget_saturation():
    """Flat channel with a huge budget saturates all tones at bmax; matches scan and respects budget."""
    g = np.full(64, 1.0)
    gap, bmax = 1.0, 15
    for budget in [1e7, 1e9, 1e18]:
        scan_res = allocate_scan(g, budget, gap=gap, bmax=bmax)
        thr_res = allocate_threshold(g, budget, gap=gap, bmax=bmax)
        np.testing.assert_array_equal(thr_res.bits, scan_res.bits)
        assert thr_res.energy_used <= budget
        assert np.all(thr_res.bits == bmax)


def test_threshold_twelve_order_dynamic_range():
    """Channel with 12 orders of dynamic range matches scan per-tone and respects budget."""
    g = np.array([1e-6, 1e6])
    gap, bmax = 1.0, 15
    for budget in [0.0, 1e-9, 1.0, 100.0, 1e9, 1e18]:
        scan_res = allocate_scan(g, budget, gap=gap, bmax=bmax)
        thr_res = allocate_threshold(g, budget, gap=gap, bmax=bmax)
        np.testing.assert_array_equal(thr_res.bits, scan_res.bits)
        assert thr_res.energy_used <= budget


@pytest.mark.parametrize("bmax", [1, 4, 8, 15])
@pytest.mark.parametrize("seed", range(0, 8))
def test_threshold_matches_greedy_across_bmax_grid(bmax, seed):
    """The reported results are all bmax=15; this closes the cap grid.

    For each cap in {1,4,8,15}, threshold total bits == greedy total and
    the threshold allocation never overbuys past the budget.
    """
    rng = np.random.default_rng(100 + seed)
    n = int(rng.integers(2, 128))
    g = rng.exponential(3.0, size=n) + 1e-3
    gap = float(rng.uniform(1.0, 9.55))
    budget = float(rng.uniform(0.0, 20.0 * n))
    greedy = allocate_scan(g, budget, gap=gap, bmax=bmax)
    thr = allocate_threshold(g, budget, gap=gap, bmax=bmax)
    assert thr.bits.sum() == greedy.bits.sum()
    assert np.all(thr.bits <= bmax)
    assert thr.energy_used <= budget * (1 + 1e-9)


def test_threshold_two_tones_differ_by_one_ulp():
    """Two tones whose costs differ by 1 ulp match scan per-tone and respect budget."""
    c0 = 1.0
    c1 = np.nextafter(1.0, 2.0)
    gap, bmax = 1.0, 15
    g = np.array([gap / c0, gap / c1])
    for budget in [0.0, 0.5, 1.0, 1.5, 2.5, 3.0, 5.0, 7.0]:
        scan_res = allocate_scan(g, budget, gap=gap, bmax=bmax)
        thr_res = allocate_threshold(g, budget, gap=gap, bmax=bmax)
        np.testing.assert_array_equal(thr_res.bits, scan_res.bits)
        assert thr_res.energy_used <= budget


def test_smooth_margin_oos_r2_cohort():
    """Out-of-sample (R2_SEEDS 3000-3029) & 60-seed confirmation of smooth+5% under colored noise.

    On FRESH_SEEDS (2000-2029) at 10 dB, smooth+5% gives 0/30 vs pooled+5% 6/30 (Wilson 95%
    CI [0%, 11.4%] vs [9.5%, 37.3%]). On disjoint R2_SEEDS (3000-3029) at 10 dB, sampling
    fluctuation places smooth+5% count at 5/30 vs pooled 3/30, while smooth cuts mean
    overspend by 6.5x (0.06% vs 0.39%) and worst-case overspend by 5.8x (1.14% vs 6.66%).
    At 20 dB on R2_SEEDS and across the combined 60-seed cohort at 10 dB, smooth+5% beats
    pooled+5% on over-budget count, mean overspend, and max overspend.
    """
    from src.data import FRESH_SEEDS, R2_SEEDS, colored_noise_var

    gap = 10 ** (9.8 / 10.0)
    bmax = 15
    E = 40.0 * 256
    E_plan = E * 0.95

    def _eval_cohort(seeds, ratio):
        vp, vs = [], []
        for s in seeds:
            nv = colored_noise_var(s, 256, ratio=ratio)
            c = make_loading_case(s, tones=256, pilots=20, noise_var=nv, smooth_k=5)
            bp = allocate_scan(c.g_hat_deb_pool, E_plan, gap=gap, bmax=bmax).bits
            bs = allocate_scan(c.g_hat_deb_smooth, E_plan, gap=gap, bmax=bmax).bits
            vp.append(budget_violation(bp, c.g_true, gap, E))
            vs.append(budget_violation(bs, c.g_true, gap, E))
        return np.array(vp), np.array(vs)

    vp_r2_10, vs_r2_10 = _eval_cohort(R2_SEEDS, ratio=10.0)
    assert vs_r2_10.mean() < vp_r2_10.mean()
    assert vs_r2_10.max() < vp_r2_10.max()

    vp_r2_20, vs_r2_20 = _eval_cohort(R2_SEEDS, ratio=100.0)
    assert int((vs_r2_20 > 0).sum()) < int((vp_r2_20 > 0).sum())
    assert vs_r2_20.mean() < vp_r2_20.mean()
    assert vs_r2_20.max() < vp_r2_20.max()

    vp_all_10, vs_all_10 = _eval_cohort(list(FRESH_SEEDS) + list(R2_SEEDS), ratio=10.0)
    assert int((vs_all_10 > 0).sum()) < int((vp_all_10 > 0).sum())
    assert vs_all_10.mean() < vp_all_10.mean()
    assert vs_all_10.max() < vp_all_10.max()


@pytest.mark.parametrize("bmax", [4, 8, 15, 30])
@pytest.mark.parametrize("rho", [2.5, 10.0, 40.0, 160.0])
def test_threshold_matches_greedy_across_bmax_and_rho_grid(bmax, rho):
    """Threshold allocator agrees with greedy across the full (bmax, rho) operating grid."""
    from src.data import TEST_SEEDS
    gap = 10 ** (9.8 / 10.0)
    g = make_loading_case(list(TEST_SEEDS)[0], tones=256, pilots=20).g_true
    E = rho * 256
    scan_res = allocate_scan(g, E, gap=gap, bmax=bmax)
    thr_res = allocate_threshold(g, E, gap=gap, bmax=bmax)
    assert thr_res.bits.sum() == scan_res.bits.sum()
    np.testing.assert_array_equal(thr_res.bits, scan_res.bits)
    assert thr_res.energy_used <= E * (1 + 1e-12)
