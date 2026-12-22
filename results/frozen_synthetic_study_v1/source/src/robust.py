"""Scenario-based risk-aware bit loading under pilot uncertainty.

This module provides two deliberately separate steps:

* ``posterior_gain_scenarios`` samples plausible channel gains conditional on
  observed pilot and noise-only statistics under the repo's Gaussian tap model.
* ``allocate_cvar_greedy`` greedily adds the increment with the smallest
  increase in empirical upper-tail energy, stopping before that risk measure
  exceeds the energy budget.

The second step is a heuristic for a coupled risk constraint. It is feasible
for its *empirical CVaR surrogate* by construction, but is not claimed to be a
globally optimal solution to the chance-constrained integer problem. Held-out
true-channel evaluation is required to assess risk calibration.
"""
from dataclasses import dataclass
import math

import numpy as np

from .common import validate_inputs


@dataclass(frozen=True)
class RobustAllocation:
    """Allocation and scenario-risk diagnostics.

    ``energy_used`` is the mean energy over input scenarios;
    ``risk_energy`` is empirical upper-tail CVaR at ``confidence``. ``remaining``
    is the budget minus this risk measure, not budget minus mean energy.
    """

    bits: np.ndarray
    energy_used: float
    risk_energy: float
    remaining: float
    increments: int
    confidence: float


@dataclass(frozen=True)
class ExactCvarResult:
    """Mixed-integer solver result for the finite scenario CVaR problem."""

    allocation: RobustAllocation
    optimal: bool
    mip_gap: float
    status: int
    message: str


def posterior_gain_scenarios(case, n_scenarios=256, seed=0,
                             assumed_delay_decay=2.0):
    """Draw posterior CNR scenarios conditional on pilot observations.

    The tap vector has the same zero-mean circular complex Gaussian prior used
    by ``make_loading_case``. The observation is the averaged unit-pilot channel
    estimate. The channel posterior plugs in the observed per-tone variance
    estimate; noise variance is then sampled from an inverse-gamma posterior
    with a Jeffreys prior using the independent noise-only observations. This
    factorized approximation is not the exact joint posterior because the
    channel and noise variance are dependent through the pilot likelihood.
    ``case.g_true`` is intentionally not read.

    This is a model-conditional posterior, not an assurance of calibration when
    the assumed tap/noise model differs from deployment.
    """
    if (case.h_hat is None or case.variance_hat is None or
            case.pilot_count is None or case.tap_count is None):
        raise ValueError("case must retain pilot and noise-only sufficient statistics")
    if int(n_scenarios) != n_scenarios or n_scenarios < 2:
        raise ValueError("n_scenarios must be an integer >= 2")
    if not np.isfinite(assumed_delay_decay) or assumed_delay_decay <= 0:
        raise ValueError("assumed_delay_decay must be finite and positive")

    y = np.asarray(case.h_hat, dtype=np.complex128)
    variance_hat = np.asarray(case.variance_hat, dtype=float)
    if y.ndim != 1 or variance_hat.shape != y.shape:
        raise ValueError("pilot statistics must be one-dimensional and shape matched")
    if not np.all(np.isfinite(y)) or not np.all(np.isfinite(variance_hat)) or np.any(variance_hat <= 0):
        raise ValueError("pilot statistics must be finite and variances positive")

    n_tones = y.size
    n_taps = int(case.tap_count)
    pilots = int(case.pilot_count)
    rng = np.random.default_rng(seed)

    tap_power = np.exp(-np.arange(n_taps, dtype=float) / assumed_delay_decay)
    tap_power /= tap_power.sum()
    tone = np.arange(n_tones, dtype=float)[:, None]
    tap = np.arange(n_taps, dtype=float)[None, :]
    design = np.exp(-2j * np.pi * tone * tap / n_tones)

    # Posterior precision for complex Gaussian taps, conditional on the
    # observed per-tone variance estimates and the averaged pilots.
    inv_obs_var = pilots / variance_hat
    precision = np.diag(1.0 / tap_power) + design.conj().T @ (inv_obs_var[:, None] * design)
    covariance = np.linalg.inv(precision)
    covariance = 0.5 * (covariance + covariance.conj().T)
    mean = covariance @ (design.conj().T @ (inv_obs_var * y))
    chol = np.linalg.cholesky(covariance + np.eye(n_taps) * 1e-14)

    z = (rng.standard_normal((n_scenarios, n_taps)) +
         1j * rng.standard_normal((n_scenarios, n_taps))) / math.sqrt(2.0)
    taps_draw = mean[None, :] + z @ chol.T
    h_draw = taps_draw @ design.T

    # With P independent circular complex noise-only samples, the likelihood
    # for variance is Gamma(shape=P, scale=variance/P). Jeffreys prior gives
    # inverse-Gamma(shape=P, scale=P*sample_mean).
    gamma_draw = rng.gamma(shape=pilots, scale=1.0, size=(n_scenarios, n_tones))
    noise_draw = pilots * variance_hat[None, :] / np.maximum(gamma_draw, 1e-300)
    gains = np.abs(h_draw) ** 2 / noise_draw
    return np.maximum(gains, 1e-12)


def empirical_upper_cvar(values, confidence=0.99):
    """Empirical upper-tail CVaR using a fractional observation at the cutoff."""
    x = np.asarray(values, dtype=float)
    if x.ndim != 1 or x.size == 0 or not np.all(np.isfinite(x)):
        raise ValueError("values must be a non-empty finite vector")
    if not np.isfinite(confidence) or not 0.0 < confidence < 1.0:
        raise ValueError("confidence must lie strictly between 0 and 1")
    tail_mass = (1.0 - confidence) * x.size
    full_n = int(math.floor(tail_mass))
    fraction = tail_mass - full_n
    take_n = full_n + 1
    tail = np.partition(x, x.size - take_n)[-take_n:]
    return float((tail.sum() - (1.0 - fraction) * tail.min()) / tail_mass)


def _upper_cvar_rows(values, confidence):
    """Vectorized empirical upper-tail CVaR for a matrix of sample rows."""
    n_scenarios = values.shape[1]
    tail_mass = (1.0 - confidence) * n_scenarios
    full_n = int(math.floor(tail_mass))
    fraction = tail_mass - full_n
    take_n = full_n + 1
    tail = np.partition(values, n_scenarios - take_n, axis=1)[:, -take_n:]
    return (tail.sum(axis=1) - (1.0 - fraction) * tail.min(axis=1)) / tail_mass


def allocate_cvar_greedy(g_scenarios, energy_budget, gap=1.0, bmax=15,
                         confidence=0.99):
    """Allocate bits using a greedy empirical-CVaR energy constraint.

    For each available next bit, compute its increase in scenario energy and
    select the tone yielding the lowest empirical CVaR of total energy. Stop
    when that candidate would exceed ``energy_budget``. This preserves prefix
    feasibility per tone and ensures the returned allocation satisfies the
    sampled CVaR constraint. Because total-energy CVaR couples tones, the greedy
    policy is a heuristic and has no global optimality guarantee.

    Parameters
    ----------
    g_scenarios : array_like, shape (S, N)
        Positive channel-to-noise ratios sampled from a predictive distribution.
    energy_budget, gap, bmax :
        Same energy model and per-tone cap as ``allocate_scan``.
    confidence : float
        CVaR confidence level, e.g. 0.99 means the fractional empirical upper
        1% tail.
    """
    scenarios = np.asarray(g_scenarios, dtype=float)
    if scenarios.ndim != 2 or scenarios.shape[0] < 2:
        raise ValueError("g_scenarios must have shape (S, N) with S >= 2")
    if not np.all(np.isfinite(scenarios)) or np.any(scenarios <= 0):
        raise ValueError("all scenario gains must be finite and positive")
    if not np.isfinite(confidence) or not 0.0 < confidence < 1.0:
        raise ValueError("confidence must lie strictly between 0 and 1")

    # Reuse the public input contract while preserving the scenario matrix.
    _, energy_budget, gap, bmax = validate_inputs(
        np.ones(scenarios.shape[1]), energy_budget, gap, bmax)
    n_scenarios, n_tones = scenarios.shape
    bits = np.zeros(n_tones, dtype=np.int64)
    inv_gap = gap / scenarios
    scenario_energy = np.zeros(n_scenarios, dtype=float)
    risk_energy = 0.0
    increments = 0

    while n_tones and np.any(bits < bmax):
        eligible = np.flatnonzero(bits < bmax)
        increments_cost = inv_gap[:, eligible] * np.exp2(bits[eligible])[None, :]
        candidate_energy = scenario_energy[None, :] + increments_cost.T
        candidate_risk = _upper_cvar_rows(candidate_energy, confidence)
        chosen_local = int(np.argmin(candidate_risk))
        next_risk = float(candidate_risk[chosen_local])
        if next_risk > energy_budget:
            break

        tone_index = int(eligible[chosen_local])
        scenario_energy += increments_cost[:, chosen_local]
        bits[tone_index] += 1
        increments += 1
        risk_energy = next_risk

    return RobustAllocation(
        bits=bits,
        energy_used=float(scenario_energy.mean()),
        risk_energy=float(risk_energy),
        remaining=float(energy_budget - risk_energy),
        increments=increments,
        confidence=float(confidence),
    )


def allocate_cvar_exact_small(g_scenarios, energy_budget, gap=1.0, bmax=15,
                              confidence=0.99, max_nodes=1_000_000):
    """Exhaustively optimize empirical-CVaR bit loading for small tone counts.

    This is an exact reference for the *finite scenario problem*, not for the
    unknown physical channel. It maximizes total integer bits subject to the
    same empirical CVaR constraint used by ``allocate_cvar_greedy``. Search is
    branch-and-bound: partial allocations whose CVaR already exceeds budget
    are infeasible, and branches unable to match the best bit total are pruned.

    The search is intentionally capped at eight tones and ``max_nodes`` visited
    nodes. It is a research benchmark for measuring greedy heuristic regret,
    not a production allocator.
    """
    scenarios = np.asarray(g_scenarios, dtype=float)
    if scenarios.ndim != 2 or scenarios.shape[0] < 2 or scenarios.shape[1] > 8:
        raise ValueError("exact reference requires shape (S, N), S >= 2, and N <= 8")
    if int(max_nodes) != max_nodes or max_nodes < 1:
        raise ValueError("max_nodes must be a positive integer")
    if not np.all(np.isfinite(scenarios)) or np.any(scenarios <= 0):
        raise ValueError("all scenario gains must be finite and positive")
    _, energy_budget, gap, bmax = validate_inputs(
        np.ones(scenarios.shape[1]), energy_budget, gap, bmax)
    if not np.isfinite(confidence) or not 0.0 < confidence < 1.0:
        raise ValueError("confidence must lie strictly between 0 and 1")

    n_scenarios, n_tones = scenarios.shape
    marginal = gap / scenarios
    # Precompute each tone's cumulative energy by bit level for cheap branching.
    tone_energy = np.zeros((n_tones, bmax + 1, n_scenarios), dtype=float)
    for i in range(n_tones):
        for level in range(1, bmax + 1):
            tone_energy[i, level] = tone_energy[i, level - 1] + marginal[:, i] * (2.0 ** (level - 1))

    bits = np.zeros(n_tones, dtype=np.int64)
    best_bits = np.zeros(n_tones, dtype=np.int64)
    best_total = -1
    best_risk = math.inf
    visited = 0

    def risk_of(energy):
        return empirical_upper_cvar(energy, confidence)

    def search(tone_index, total_bits, scenario_energy):
        nonlocal visited, best_total, best_risk, best_bits
        visited += 1
        if visited > max_nodes:
            raise RuntimeError(
                f"exact search exceeded max_nodes={max_nodes}; reduce tones/bmax or raise the limit")
        if total_bits + (n_tones - tone_index) * bmax < best_total:
            return
        if tone_index == n_tones:
            current_risk = risk_of(scenario_energy)
            if (total_bits > best_total or
                    (total_bits == best_total and current_risk < best_risk)):
                best_total = total_bits
                best_risk = current_risk
                best_bits = bits.copy()
            return

        for level in range(bmax, -1, -1):
            candidate_energy = scenario_energy + tone_energy[tone_index, level]
            if risk_of(candidate_energy) > energy_budget:
                continue
            bits[tone_index] = level
            search(tone_index + 1, total_bits + level, candidate_energy)
        bits[tone_index] = 0

    search(0, 0, np.zeros(n_scenarios, dtype=float))
    if best_total < 0:  # Zero bits always has zero energy for a non-negative budget.
        raise RuntimeError("no feasible allocation found")
    best_scenario_energy = np.zeros(n_scenarios, dtype=float)
    for i, level in enumerate(best_bits):
        best_scenario_energy += tone_energy[i, int(level)]
    return RobustAllocation(
        bits=best_bits,
        energy_used=float(best_scenario_energy.mean()),
        risk_energy=float(best_risk),
        remaining=float(energy_budget - best_risk),
        increments=int(best_total),
        confidence=float(confidence),
    )


def allocate_cvar_milp(g_scenarios, energy_budget, gap=1.0, bmax=15,
                       confidence=0.99, time_limit=60.0):
    """Solve the finite-scenario CVaR bit-loading problem with a MILP.

    Uses SciPy's HiGHS-backed mixed-integer solver. Each tone selects exactly
    one integer bit level; a Rockafellar-Uryasev linearization constrains the
    empirical upper-tail CVaR of total energy. If the time limit is reached,
    the returned incumbent is marked ``optimal=False`` and includes its MIP gap.
    This solves the finite-scenario surrogate, not the unknown-channel problem.
    """
    scenarios = np.asarray(g_scenarios, dtype=float)
    if scenarios.ndim != 2 or scenarios.shape[0] < 2:
        raise ValueError("g_scenarios must have shape (S, N) with S >= 2")
    if not np.all(np.isfinite(scenarios)) or np.any(scenarios <= 0):
        raise ValueError("all scenario gains must be finite and positive")
    _, energy_budget, gap, bmax = validate_inputs(
        np.ones(scenarios.shape[1]), energy_budget, gap, bmax)
    if not np.isfinite(confidence) or not 0.0 < confidence < 1.0:
        raise ValueError("confidence must lie strictly between 0 and 1")
    if not np.isfinite(time_limit) or time_limit <= 0:
        raise ValueError("time_limit must be finite and positive")

    try:
        from scipy.optimize import Bounds, LinearConstraint, milp
        from scipy.sparse import coo_array
    except ImportError as exc:
        raise ImportError("allocate_cvar_milp requires SciPy >= 1.9") from exc

    n_scenarios, n_tones = scenarios.shape
    n_levels = bmax + 1
    n_x = n_tones * n_levels
    eta_idx = n_x
    u_start = n_x + 1
    n_vars = u_start + n_scenarios
    n_rows = n_tones + n_scenarios + 1

    def x_idx(i, level):
        return i * n_levels + level

    objective = np.zeros(n_vars, dtype=float)
    integrality = np.zeros(n_vars, dtype=np.uint8)
    lower = np.zeros(n_vars, dtype=float)
    upper = np.full(n_vars, np.inf, dtype=float)
    for i in range(n_tones):
        for level in range(n_levels):
            objective[x_idx(i, level)] = -float(level)
            integrality[x_idx(i, level)] = 1
            upper[x_idx(i, level)] = 1.0
    lower[eta_idx] = -np.inf
    upper[eta_idx] = np.inf
    lower[u_start:] = 0.0

    row_idx, col_idx, data = [], [], []
    lower_rows = np.full(n_rows, -np.inf, dtype=float)
    upper_rows = np.full(n_rows, np.inf, dtype=float)
    # One bit-level choice per tone.
    for i in range(n_tones):
        lower_rows[i] = upper_rows[i] = 1.0
        for level in range(n_levels):
            row_idx.append(i)
            col_idx.append(x_idx(i, level))
            data.append(1.0)

    # Scenario energy - eta - excess_s <= 0.
    for s in range(n_scenarios):
        row = n_tones + s
        upper_rows[row] = 0.0
        for i in range(n_tones):
            inv_gain = gap / scenarios[s, i]
            for level in range(n_levels):
                energy = inv_gain * (2.0 ** level - 1.0)
                if energy:
                    row_idx.append(row)
                    col_idx.append(x_idx(i, level))
                    data.append(energy)
        row_idx.extend((row, row))
        col_idx.extend((eta_idx, u_start + s))
        data.extend((-1.0, -1.0))

    # eta + mean(excess)/(1-confidence) <= budget.
    risk_row = n_tones + n_scenarios
    upper_rows[risk_row] = energy_budget
    row_idx.append(risk_row)
    col_idx.append(eta_idx)
    data.append(1.0)
    excess_weight = 1.0 / ((1.0 - confidence) * n_scenarios)
    for s in range(n_scenarios):
        row_idx.append(risk_row)
        col_idx.append(u_start + s)
        data.append(excess_weight)

    matrix = coo_array((data, (row_idx, col_idx)), shape=(n_rows, n_vars)).tocsr()
    result = milp(
        objective,
        integrality=integrality,
        bounds=Bounds(lower, upper),
        constraints=LinearConstraint(matrix, lower_rows, upper_rows),
        options={"time_limit": float(time_limit), "mip_rel_gap": 0.0},
    )
    if result.x is None:
        raise RuntimeError(f"CVaR MILP returned no incumbent: {result.message}")

    chosen = result.x[:n_x].reshape(n_tones, n_levels).argmax(axis=1)
    scenario_energy = np.sum(
        (gap / scenarios) * (np.exp2(chosen)[None, :] - 1.0), axis=1)
    risk_energy = empirical_upper_cvar(scenario_energy, confidence)
    allocation = RobustAllocation(
        bits=chosen.astype(np.int64),
        energy_used=float(scenario_energy.mean()),
        risk_energy=float(risk_energy),
        remaining=float(energy_budget - risk_energy),
        increments=int(chosen.sum()),
        confidence=float(confidence),
    )
    return ExactCvarResult(
        allocation=allocation,
        optimal=bool(result.success),
        mip_gap=float(getattr(result, "mip_gap", np.nan)),
        status=int(result.status),
        message=str(result.message),
    )


