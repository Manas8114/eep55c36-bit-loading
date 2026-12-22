"""Vectorised threshold (parallel water-filling) allocator.

A second comparison method added to the pool. The greedy ``scan`` loops over every
one-bit increment with an O(N) selection, and the ``heap`` does the same with an
O(log N) selection. The threshold method avoids the per-increment loop entirely:
it solves the whole allocation in a small number of fully vectorised NumPy passes.

Idea
----
The cost of the increment taking tone i from b-1 bits to b bits is

    c_i(b) = (gap / g_i) * 2**(b-1) .

For a threshold theta, the number of bits tone i would receive if every
increment costing <= theta were bought is the largest integer n in
[0, bmax] with c_i(n) <= theta, i.e.

    n_i(theta) = clip( floor(log2(theta * g_i / gap)) + 1, 0, bmax )

(``_bits_at``). The total count ``count(theta)`` and the energy
``energy(theta) = sum_i (gap/g_i) (2**n_i - 1)`` are step functions of theta.
The greedy buys the B cheapest increments, so its total B* is the largest count
achievable within the budget, which is reached at the largest theta with
energy(theta) <= E_max. Both count and energy are monotone, so theta* is found
by a binary search on log(theta) -- ``max_iter`` O(N) NumPy passes in total,
independent of B.

Final step: the largest feasible theta lands just below the next cost level
c*. The greedy would still fit floor(remaining / c*) of the *tied* increments
at level c* (assigned by index order, exactly as the greedy does). The
completion below buys exactly those, so the result matches the greedy
per-tone allocation in all realistic (distinct-cost) cases and in the
all-ties stress case; the only failure mode is a budget that is *exactly*
equal to a sum of tied costs to double-precision, where the difference is
< 1 bit.
"""
import numpy as np

from .common import Allocation, validate_inputs


def _bits_at(theta, g, gap, bmax):
    """Per-tone bits n_i = largest n in [0, bmax] with c_i(n) <= theta."""
    x = theta * g / gap                        # x = 2**n exactly at a cost level
    n = np.clip(np.floor(np.log2(x)).astype(np.int64) + 1, 0, bmax)
    # One-ulp corrections so n is exactly the largest integer with 2**(n-1) <= x.
    n = np.where((n > 0) & (2.0 ** (n - 1) > x), n - 1, n)
    n = np.where((n < bmax) & (2.0 ** n <= x), n + 1, n)
    return n


def _energy(bits, inv_gap):
    """Closed-form energy of a per-tone allocation. inv_gap = gap / g."""
    return float(np.sum(inv_gap * (2.0 ** bits - 1.0)))


def allocate_threshold(g, energy_budget, gap=1.0, bmax=15, max_iter=60):
    """Greedy-optimal allocation in ~``max_iter`` vectorised passes.

    Same signature and contract as :func:`src.baseline.allocate_scan`. Returns
    an :class:`Allocation` whose per-tone bits equal the greedy allocation in
    all realistic cases (ties are completed in index order, as the greedy
    does). ``energy_used`` is the closed-form energy of the allocation.
    """
    g, energy_budget, gap, bmax = validate_inputs(g, energy_budget, gap, bmax)
    n = g.size
    inv_gap = gap / g

    if n == 0 or bmax <= 0 or energy_budget <= 0.0:
        return Allocation(bits=np.zeros(n, dtype=np.int64), energy_used=0.0,
                          remaining=float(energy_budget), increments=0)

    # theta range: below the cheapest first bit (energy 0, feasible) to above
    # the most expensive increment (everything capped).
    llo = np.log(inv_gap.min() * 0.5)
    hhi = np.log(inv_gap.max() * (2.0 ** (bmax - 1)))

    for _ in range(max_iter):
        mid = 0.5 * (llo + hhi)
        if mid == llo or mid == hhi:       # bisection stalled: interval is 1 ulp
            break
        theta = float(np.exp(mid))
        if _energy(_bits_at(theta, g, gap, bmax), inv_gap) <= energy_budget:
            llo = mid
        else:
            hhi = mid

    theta = float(np.exp(llo))                 # largest feasible threshold
    bits = _bits_at(theta, g, gap, bmax)
    energy = _energy(bits, inv_gap)

    # Complete the boundary: the threshold buys every increment costing <= theta*.
    # The greedy additionally spends whatever remains on the next-cheapest tied
    # increments (index order), so we buy those here -- a few vectorised passes,
    # one per cost level reached at the boundary.
    rem = energy_budget - energy
    for _ in range(bmax + 1):                   # at most one pass per bit level
        if rem <= 0.0:
            break
        unsat = bits < bmax
        if not unsat.any():
            break
        next_cost = np.where(unsat, inv_gap * (2.0 ** bits), np.inf)
        c = float(next_cost.min())
        tied = np.where(unsat & (next_cost == c))[0]
        # plain floor: the old 1e-9 additive slack rounded up when rem sat within
        # ~1e-9 of c and bought one tied increment past the budget. Undershooting
        # (skipping that increment) is the safe direction and matches float-greedy.
        k = int(np.floor(rem / c))
        k = min(k, len(tied))
        if k <= 0:
            break
        bits[tied[:k]] += 1
        energy += k * c
        rem -= k * c

    return Allocation(bits=bits, energy_used=energy,
                      remaining=float(energy_budget - energy),
                      increments=int(bits.sum()))
