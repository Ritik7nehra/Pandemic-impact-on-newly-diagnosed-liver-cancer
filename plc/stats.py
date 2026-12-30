"""Statistical comparisons. Every function is deterministic for a given input."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

from plc import config

Z95 = stats.norm.ppf(0.975)
NAN = float("nan")


def wilson(k: int, n: int) -> tuple[float, float, float]:
    """Proportion with its Wilson 95% interval."""
    if n == 0:
        return NAN, NAN, NAN
    p = k / n
    denom = 1 + Z95**2 / n
    centre = (p + Z95**2 / (2 * n)) / denom
    half = Z95 * math.sqrt(p * (1 - p) / n + Z95**2 / (4 * n**2)) / denom
    return p, max(0.0, centre - half), min(1.0, centre + half)


def newcombe_diff(k1: int, n1: int, k2: int, n2: int) -> tuple[float, float, float]:
    """p2 - p1 with Newcombe's hybrid score 95% interval."""
    if n1 == 0 or n2 == 0:
        return NAN, NAN, NAN
    p1, l1, u1 = wilson(k1, n1)
    p2, l2, u2 = wilson(k2, n2)
    diff = p2 - p1
    return diff, diff - math.hypot(p2 - l2, u1 - p1), diff + math.hypot(u2 - p2, p1 - l1)


def rate_ratio(before: int, after: int) -> tuple[float, float, float, float]:
    """Ratio of two counts over equal-length windows, exact conditional interval and p-value.

    Assumes counts are Poisson. It does not allow for any underlying trend.
    """
    if before == 0 or after == 0:
        return NAN, NAN, NAN, NAN
    test = stats.binomtest(after, before + after, 0.5)
    low, high = test.proportion_ci(method="exact")
    return after / before, low / (1 - low), high / (1 - high), test.pvalue


def fisher_p(k1: int, n1: int, k2: int, n2: int) -> float:
    return float(stats.fisher_exact([[k1, n1 - k1], [k2, n2 - k2]])[1])


def chi_square(table: np.ndarray, n_resamples: int = 20000) -> tuple[float, float, str]:
    """Return (p-value, Cramer's V, method). Monte Carlo when expected counts are small."""
    t = np.asarray(table, dtype=float)
    t = t[t.sum(axis=1) > 0][:, t.sum(axis=0) > 0] if t.size else t
    if t.ndim != 2 or min(t.shape) < 2:
        return NAN, NAN, "not estimable"
    expected = np.outer(t.sum(axis=1), t.sum(axis=0)) / t.sum()
    observed = float(((t - expected) ** 2 / expected).sum())
    cramers_v = math.sqrt(observed / (t.sum() * (min(t.shape) - 1)))
    if (expected >= 5).all():
        dof = (t.shape[0] - 1) * (t.shape[1] - 1)
        return float(stats.chi2.sf(observed, dof)), cramers_v, "Pearson chi-square"
    sampler = stats.random_table(t.sum(axis=1).astype(int), t.sum(axis=0).astype(int))
    sims = sampler.rvs(n_resamples, random_state=np.random.default_rng(config.SEED))
    statistic = ((sims - expected) ** 2 / expected).sum(axis=(1, 2))
    p = (1 + int((statistic >= observed - 1e-9).sum())) / (n_resamples + 1)
    return p, cramers_v, "Pearson chi-square, Monte Carlo"


def median_difference(before: np.ndarray, after: np.ndarray, n_boot: int = 5000) -> tuple[float, float, float]:
    """median(after) - median(before) with a percentile bootstrap 95% interval."""
    if len(before) < 2 or len(after) < 2:
        return NAN, NAN, NAN
    rng = np.random.default_rng(config.SEED)
    boot_before = np.median(rng.choice(before, (n_boot, len(before))), axis=1)
    boot_after = np.median(rng.choice(after, (n_boot, len(after))), axis=1)
    low, high = np.percentile(boot_after - boot_before, [2.5, 97.5])
    return float(np.median(after) - np.median(before)), float(low), float(high)


def mann_whitney(before: np.ndarray, after: np.ndarray) -> tuple[float, float]:
    """Return (p-value, Cliff's delta). Positive delta means larger values after."""
    if len(before) < 2 or len(after) < 2:
        return NAN, NAN
    result = stats.mannwhitneyu(after, before, alternative="two-sided")
    return float(result.pvalue), float(2 * result.statistic / (len(before) * len(after)) - 1)


def mean_difference(before: np.ndarray, after: np.ndarray) -> tuple[float, float, float, float]:
    """Welch: mean(after) - mean(before), 95% interval and p-value."""
    if len(before) < 2 or len(after) < 2:
        return NAN, NAN, NAN, NAN
    result = stats.ttest_ind(after, before, equal_var=False)
    interval = result.confidence_interval(0.95)
    return float(np.mean(after) - np.mean(before)), float(interval.low), float(interval.high), float(result.pvalue)


# Survival -------------------------------------------------------------------


def _survfunc(time: np.ndarray, event: np.ndarray) -> sm.SurvfuncRight:
    return sm.SurvfuncRight(np.asarray(time, dtype=float), np.asarray(event, dtype=int))


def km_median(time: np.ndarray, event: np.ndarray) -> tuple[float, float, float]:
    """Kaplan-Meier median with 95% interval. NaN where the curve never gets that low.

    The median is the first time survival is at or below 50%, as SPSS reports it.
    statsmodels' `quantile` uses a strict inequality and skips to the next death when
    the curve sits exactly on 50%.
    """
    if len(time) == 0 or not np.any(event):
        return NAN, NAN, NAN
    curve = _survfunc(time, event)
    reached = np.flatnonzero(curve.surv_prob <= 0.5 + 1e-9)
    median = float(curve.surv_times[reached[0]]) if len(reached) else NAN
    with np.errstate(divide="ignore", invalid="ignore"):  # log-log transform at S = 0 or 1
        bounds = curve.quantile_ci(0.5)
    low, high = (float(v) if np.isfinite(v) else NAN for v in bounds)
    return median, low, high


def survival_at(time: np.ndarray, event: np.ndarray, horizon: float) -> dict:
    """Survival at `horizon`. An exact proportion when nobody is censored before it."""
    time, event = np.asarray(time, dtype=float), np.asarray(event, dtype=bool)
    n = len(time)
    if n == 0:
        return {"value": NAN, "low": NAN, "high": NAN, "se": NAN, "k": None, "n": 0, "exact": False}
    if not np.any(~event & (time < horizon)):
        k = int(np.sum((time > horizon) | (~event & (time >= horizon))))
        p, low, high = wilson(k, n)
        return {"value": p, "low": low, "high": high, "se": math.sqrt(p * (1 - p) / n), "k": k, "n": n, "exact": True}
    if time.max() < horizon:
        return {"value": NAN, "low": NAN, "high": NAN, "se": NAN, "k": None, "n": n, "exact": False}
    curve = _survfunc(time, event)
    index = np.searchsorted(curve.surv_times, horizon, side="right") - 1
    p = 1.0 if index < 0 else float(curve.surv_prob[index])
    se = 0.0 if index < 0 else float(curve.surv_prob_se[index])
    if 0 < p < 1:  # log-log interval stays inside 0..1
        theta = Z95 * se / (p * abs(math.log(p)))
        low, high = p ** math.exp(theta), p ** math.exp(-theta)
    else:
        low, high = p, p
    return {"value": p, "low": low, "high": high, "se": se, "k": None, "n": n, "exact": False}


def rmst(time: np.ndarray, event: np.ndarray, tau: float) -> tuple[float, float]:
    """Restricted mean survival time up to `tau` with its Greenwood standard error."""
    time, event = np.asarray(time, dtype=float), np.asarray(event, dtype=bool)
    if len(time) == 0 or (time.max() < tau and not event[time == time.max()].all()):
        return NAN, NAN
    event_times = np.unique(time[event & (time <= tau)])
    at_risk = np.array([(time >= t).sum() for t in event_times], dtype=float)
    deaths = np.array([(event & (time == t)).sum() for t in event_times], dtype=float)
    survival = np.cumprod(1 - deaths / at_risk)
    widths = np.diff(np.concatenate([[0.0], event_times, [tau]]))
    areas = widths * np.concatenate([[1.0], survival])
    area_after = areas[1:][::-1].cumsum()[::-1]  # area from each event time to tau
    with np.errstate(divide="ignore", invalid="ignore"):
        terms = area_after**2 * deaths / (at_risk * (at_risk - deaths))
    variance = float(np.nansum(np.where(np.isfinite(terms), terms, 0.0)))
    return float(areas.sum()), math.sqrt(variance)


def difference_from_se(before: float, before_se: float, after: float, after_se: float) -> tuple[float, float, float]:
    diff = after - before
    half = Z95 * math.hypot(before_se, after_se)
    return diff, diff - half, diff + half


def log_rank(time: np.ndarray, event: np.ndarray, group: np.ndarray) -> float:
    if len(np.unique(group)) < 2 or not np.any(event):
        return NAN
    _, p = sm.duration.survdiff(np.asarray(time, float), np.asarray(event, int), np.asarray(group))
    return float(p)


def cox_hazard_ratio(frame: pd.DataFrame, stratify_by_type: bool, truncate: float | None = None) -> tuple[float, float, float, float]:
    """Pandemic vs pre-pandemic hazard ratio adjusted for age and gender.

    Stage, size and presentation are deliberately not adjusted for: the pandemic may
    have changed them, so adjusting would remove part of what is being described.
    """
    if frame["Cohort"].nunique() < 2 or int(frame["Death_Flag"].sum()) < 20:
        return NAN, NAN, NAN, NAN
    time = frame["Survival_Months"].clip(lower=0.01).to_numpy(float)
    event = frame["Death_Flag"].to_numpy(int)
    if truncate is not None:
        event = np.where(time <= truncate, event, 0)
        time = np.minimum(time, truncate)
    design = np.column_stack(
        [
            (frame["Cohort"] == config.PAN).to_numpy(float),
            frame["Age"].to_numpy(float) / 10,
            (frame["Gender"] == "M").to_numpy(float),
        ]
    )
    keep = np.ptp(design, axis=0) > 0  # a filter can leave age or gender constant
    keep[0] = True
    design = design[:, keep]
    strata = frame["Cancer_Type_Simple"].to_numpy() if stratify_by_type else None
    try:
        result = sm.PHReg(time, design, status=event, strata=strata, ties="efron").fit()
    except np.linalg.LinAlgError:
        return NAN, NAN, NAN, NAN
    low, high = result.conf_int()[0]
    return float(np.exp(result.params[0])), float(np.exp(low)), float(np.exp(high)), float(result.pvalues[0])


def holm(p_values: list[float]) -> list[float]:
    """Holm step-down adjustment. NaN entries stay NaN and are not counted."""
    valid = [(p, i) for i, p in enumerate(p_values) if not math.isnan(p)]
    adjusted = [NAN] * len(p_values)
    running = 0.0
    for rank, (p, i) in enumerate(sorted(valid)):
        running = max(running, min(1.0, (len(valid) - rank) * p))
        adjusted[i] = running
    return adjusted
