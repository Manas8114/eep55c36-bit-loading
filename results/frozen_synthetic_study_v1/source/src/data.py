"""Synthetic DMT/OFDM channels for the bit-loading experiments.

All observations produced here are SYNTHETIC. ``make_loading_case`` follows the
generator in the course mathematical guide (Track D, page 3); the two stress
variants are additions documented in the README.

Seed convention (fixed before any final test was run)
-----------------------------------------------------
development : 0 - 19      (debugging, choosing problem sizes)
validation  : 100 - 119   (choosing the energy-per-tone value rho and timing repeats)
final test  : 1000 - 1029 (reported results only; the small frozen test contract)
fresh       : 2000 - 2029 (re-run of the final numbers: 1000-1029 had been iterated
                           on during debugging, so the report numbers use this set)
r2 / oos    : 3000 - 3029 (disjoint out-of-sample cohort for validation of smooth_k=5 + margin)
"""
from dataclasses import dataclass

import numpy as np 

DEV_SEEDS = range(0, 20)
VAL_SEEDS = range(100, 120)
TEST_SEEDS = range(1000, 1030)
FRESH_SEEDS = range(2000, 2030)
R2_SEEDS = range(3000, 3030)


@dataclass(frozen=True)
class LoadingCase:
    """One independent channel realisation.

    Attributes
    ----------
    seed : int
    g_true : np.ndarray, shape (N,)
        True channel-to-noise ratio per unit energy |h_i|^2 / sigma^2 (ideal information).
    g_hat : np.ndarray, shape (N,)
        Naive ratio estimate |h_hat|^2 / variance_hat from noisy pilots and noise-only
        observations. The numerator power has an additive pilot-noise expectation
        sigma^2/P; the random ratio does not inherit that same additive bias formula.
    g_hat_deb : np.ndarray, shape (N,), optional
        Per-tone first-order numerator-corrected ratio: (|h_hat|^2 - variance_hat/P) /
        variance_hat, clamped at 0. The subtraction targets the additive pilot-noise
        term in channel power; it does not make the random ratio exactly unbiased.
        The per-tone denominator is noisy and clamping also changes the expectation.
    g_hat_deb_pool : np.ndarray, shape (N,), optional
        Pooled debiased estimate: (|h_hat|^2 - sigma_pool^2/P) / sigma_pool^2, where
        sigma_pool^2 is the global mean of the per-tone noise-variance estimates. Pooling
        across tones greatly reduces the noise in the denominator, removing most of the
        calibration overspend. Standard in practical DSL systems.
    g_hat_deb_smooth : np.ndarray, shape (N,), optional
        Smoothed per-tone debiased estimate: (|h_hat|^2 - variance_hat/P) / var_smooth,
        where var_smooth is a circular moving-average of variance_hat over smooth_k
        neighbors. Fixes the systematic edge mismatch of the pooled estimator under
        colored noise.
    h_hat : np.ndarray, shape (N,), complex
        Averaged unit-pilot channel estimate retained for posterior scenario generation.
    variance_hat : np.ndarray, shape (N,), float
        Per-tone noise-only sample variance retained for posterior scenario generation.
    pilot_count, tap_count : int
        Observation and channel-model dimensions associated with the retained statistics.
    """

    seed: int
    g_true: np.ndarray
    g_hat: np.ndarray
    g_hat_deb: np.ndarray = None
    g_hat_deb_pool: np.ndarray = None
    g_hat_deb_smooth: np.ndarray = None
    # Sufficient pilot statistics retained for posterior scenario generation.
    # These are observed estimates; the true channel/noise realization is not
    # passed to the robust allocator.
    h_hat: np.ndarray = None
    variance_hat: np.ndarray = None
    pilot_count: int = None
    tap_count: int = None


def make_loading_case(seed, tones=64, taps=8, noise_var=0.1, pilots=20,
                      delay_decay=2.0, smooth_k=None):
    """Generate one multipath channel and its calibrated estimate.

    Parameters
    ----------
    seed : int
        Seed for ``numpy.random.default_rng`` (makes the case reproducible).
    tones : int
        Number of DMT tones N.
    taps : int
        Number of delayed channel taps L.
    noise_var : float or (tones,) array
        Complex noise variance sigma^2 (> 0), white (scalar) or colored (per-tone
        array, e.g. from :func:`colored_noise_var`).
    pilots : int
        Number of unit-pilot and noise-only observations used for calibration.
    delay_decay : float
        Tap powers decay as exp(-l / delay_decay). 2.0 is the guide's profile;
        a larger value gives a more frequency-selective channel (stress case).

    Returns
    -------
    LoadingCase
        ``g_true`` and ``g_hat`` both have shape (tones,), are positive and finite.
    """
    rng = np.random.default_rng(seed)
    power = np.exp(-np.arange(taps) / delay_decay)
    power /= power.sum()

    channel_taps = np.sqrt(power / 2) * (
        rng.normal(size=taps) + 1j * rng.normal(size=taps))
    h = np.fft.fft(channel_taps, n=tones)

    # Per-tone noise variances (white when the scalar default is used; colored in
    # the stress case via colored_noise_var). Every noise sample is scaled by the
    # sqrt of its own tone's variance, so the pilot/noise-only statistics are
    # correct tone by tone.
    nv = np.broadcast_to(np.asarray(noise_var, dtype=float), (tones,))
    if not (np.all(nv > 0) and np.all(np.isfinite(nv))):
        raise ValueError("noise_var must be positive and finite")

    # Noisy unit-pilot observations: y = h + noise; averaging estimates h.
    # nv is shape (tones,) so it broadcasts against the (pilots, tones) noise
    # matrix on the tone (last) axis.
    scale = np.sqrt(nv / 2.0)
    noise = scale * (
        rng.normal(size=(pilots, tones)) + 1j * rng.normal(size=(pilots, tones)))
    h_hat = (h[None, :] + noise).mean(axis=0)

    # Independent noise-only calibration observations estimate sigma^2 per tone.
    noise_only = scale * (
        rng.normal(size=(pilots, tones)) + 1j * rng.normal(size=(pilots, tones)))
    variance_hat = np.mean(np.abs(noise_only) ** 2, axis=0)

    g_true = np.maximum(np.abs(h) ** 2 / nv, 1e-12)
    g_hat = np.maximum(np.abs(h_hat) ** 2 / np.maximum(variance_hat, 1e-12), 1e-12)

    # Debiased estimates.
    # The P averaged pilot observations estimate h, so |h_hat|^2 =
    # |(h + n_bar)|^2 where n_bar has variance sigma_i^2/P on tone i. Averaging
    # over the pilots, E[|h_hat_i|^2] = |h_i|^2 + sigma_i^2/P.
    #
    # (a) per-tone: denominator is the noisy per-tone variance_hat -> still
    #     biased under white noise, and the *correct* denominator under
    #     colored noise.
    variance_hat = np.maximum(variance_hat, 1e-12)
    g_hat_deb = np.maximum(
        (np.abs(h_hat) ** 2 - variance_hat / pilots) / variance_hat, 1e-12)

    # (b) pooled: denominator is the global mean of the noise-variance estimates
    #     (sigma_pool^2), which averages over all tones and is far less noisy than any
    #     single tone's variance_hat. Under white noise this removes most of the
    #     remaining overspend; under *colored* noise it matches the tones whose true
    #     variance sits near the mean but misestimates the extremes.
    sigma_pool2 = float(np.mean(variance_hat))
    g_hat_deb_pool = np.maximum(
        (np.abs(h_hat) ** 2 - sigma_pool2 / pilots) / sigma_pool2, 1e-12)

    # (c) smoothed per-tone: denominator is a circular moving average of
    #     variance_hat over smooth_k neighbors (default 5). Under colored noise
    #     this tracks the true noise spectrum shape while averaging out the
    #     per-tone noise estimation variance.
    if smooth_k is True:
        smooth_k = 5
    if smooth_k:
        k = int(smooth_k)
        half = k // 2
        var_smooth = np.mean(
            [np.roll(variance_hat, -shift) for shift in range(-half, half + 1)],
            axis=0)
        var_smooth = np.maximum(var_smooth, 1e-12)
        g_hat_deb_smooth = np.maximum(
            (np.abs(h_hat) ** 2 - variance_hat / pilots) / var_smooth, 1e-12)
    else:
        g_hat_deb_smooth = None

    return LoadingCase(seed=int(seed), g_true=g_true, g_hat=g_hat,
                       g_hat_deb=g_hat_deb, g_hat_deb_pool=g_hat_deb_pool,
                       g_hat_deb_smooth=g_hat_deb_smooth,
                       h_hat=h_hat.copy(), variance_hat=variance_hat.copy(),
                       pilot_count=int(pilots), tap_count=int(taps))


def make_flat_case(tones=64, value=10.0):
    """Stress case: a perfectly flat channel (every tone has the same g).

    Every selection is then an exact tie, so this checks that the two methods apply
    the same first-index tie rule. Returns an array of shape (tones,).
    """
    return np.full(tones, float(value))


def colored_noise_var(seed, tones, ratio=10.0, mean_var=0.1):
    """Per-tone noise variance for the colored-noise stress case.

    The tone noise powers form a smooth spectrum spanning ``ratio`` dB of
    dynamic range across the band (randomly flipped end-to-end per seed),
    normalised to mean ``mean_var`` so the mean g matches the white case.
    """
    rng = np.random.default_rng(2 ** 32 + int(seed))
    spec = ratio ** np.linspace(0.0, 1.0, tones, endpoint=False)
    if rng.random() < 0.5:
        spec = spec[::-1]
    return mean_var * spec / spec.mean()
