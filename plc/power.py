"""Design calculations: detectable differences, trial sample size and a simulated trial.

These start from group sizes and a baseline rate, never from an observed difference,
so none of them is "observed power". The trial is hypothetical and its data are simulated.
"""
from __future__ import annotations

import math

import numpy as np
from scipy import optimize, stats

from plc import config
from plc.stats import newcombe_diff

ALPHA = 0.05
POWER = 0.80

# The hypothetical reminder trial in docs/experiment_protocol.md. These are assumptions, not findings.
TRIAL_CONTROL = 0.60
TRIAL_TREATMENT = 0.70
TRIAL_DROPOUT = 0.10


def power_two_proportions(p1: float, p2: float, n1: int, n2: int, alpha: float = ALPHA) -> float:
    """Power of the two-sided two-proportion z-test (normal approximation)."""
    pooled = (n1 * p1 + n2 * p2) / (n1 + n2)
    se_null = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    se_alternative = math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    if se_alternative == 0:
        return 1.0 if p1 != p2 else alpha
    z = stats.norm.ppf(1 - alpha / 2)
    return float(stats.norm.cdf((abs(p2 - p1) - z * se_null) / se_alternative))


def detectable_difference(p1: float, n1: int, n2: int, direction: int, power: float = POWER, alpha: float = ALPHA) -> float:
    """Smallest absolute change from `p1` (up if direction is 1, down if -1) with the target power.

    NaN when even a change to 100% or 0% would not reach it.
    """
    room = 1 - p1 if direction > 0 else p1
    shortfall = lambda d: power_two_proportions(p1, p1 + direction * d, n1, n2, alpha) - power  # noqa: E731
    if room <= 0 or shortfall(room) < 0:
        return float("nan")
    return float(optimize.brentq(shortfall, 1e-9, room))


def detectable_hazard_ratio(events: int, n1: int, n2: int, power: float = POWER, alpha: float = ALPHA) -> float:
    """Schoenfeld: smallest hazard ratio above 1 detectable with `events` deaths. Its inverse is the ratio below 1."""
    share = n1 / (n1 + n2)
    z = stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)
    return float(math.exp(z / math.sqrt(events * share * (1 - share))))


def sample_size_two_proportions(p1: float, p2: float, power: float = POWER, alpha: float = ALPHA) -> int:
    """Patients per arm, equal arms, before any allowance for dropout."""
    pooled = (p1 + p2) / 2
    top = stats.norm.ppf(1 - alpha / 2) * math.sqrt(2 * pooled * (1 - pooled))
    top += stats.norm.ppf(power) * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))
    return math.ceil((top / (p2 - p1)) ** 2)


def inflate_for_dropout(n: int, dropout: float) -> int:
    return math.ceil(n / (1 - dropout))


def z_test_p(k1, n1, k2, n2):
    """Two-sided pooled two-proportion z-test. Works on arrays."""
    k1, n1, k2, n2 = (np.asarray(v, dtype=float) for v in (k1, n1, k2, n2))
    pooled = (k1 + k2) / (n1 + n2)
    se = np.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    with np.errstate(divide="ignore", invalid="ignore"):
        z = np.where(se > 0, (k2 / n2 - k1 / n1) / se, 0.0)
    return 2 * stats.norm.sf(np.abs(z))


def simulate_trial(randomised_per_arm: int, control: float, treatment: float, dropout: float, seed: int = config.SEED) -> dict:
    """One SIMULATED two-arm trial: randomise, lose some outcomes at random, analyse the rest."""
    rng = np.random.default_rng(seed)
    arm = rng.integers(0, 2, randomised_per_arm * 2)  # simple randomisation, so arms differ a little
    seen = rng.random(len(arm)) >= dropout
    outcome = rng.random(len(arm)) < np.where(arm == 1, treatment, control)
    assigned = [int((arm == a).sum()) for a in (0, 1)]
    analysed = [int(((arm == a) & seen).sum()) for a in (0, 1)]
    hits = [int(((arm == a) & seen & outcome).sum()) for a in (0, 1)]
    difference, low, high = newcombe_diff(hits[0], analysed[0], hits[1], analysed[1])
    return {
        "assigned": assigned,
        "analysed": analysed,
        "on_time": hits,
        "difference": difference,
        "low": low,
        "high": high,
        "p": float(z_test_p(hits[0], analysed[0], hits[1], analysed[1])),
        "ratio_check_p": float(stats.binomtest(assigned[0], sum(assigned), 0.5).pvalue),
    }


def rejection_rate(n_per_arm: int, control: float, treatment: float, repeats: int = 20000, seed: int = config.SEED) -> float:
    """Share of simulated trials with p below ALPHA: power, or the false-positive rate when the arms are equal."""
    rng = np.random.default_rng(seed)
    k1 = rng.binomial(n_per_arm, control, repeats)
    k2 = rng.binomial(n_per_arm, treatment, repeats)
    return float(np.mean(z_test_p(k1, n_per_arm, k2, n_per_arm) < ALPHA))
