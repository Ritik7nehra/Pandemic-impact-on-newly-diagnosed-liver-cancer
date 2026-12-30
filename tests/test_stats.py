"""Statistics checked against textbook values and independent implementations."""
import math

import numpy as np
import pandas as pd
import pytest
from scipy import optimize
from scipy import stats as scipy_stats

from plc import config, stats

rng = np.random.default_rng(1)
TIME = np.round(rng.exponential(12, 120), 1)
EVENT = rng.random(120) < 0.7
GROUP = np.repeat(["a", "b"], 60)


def test_cox_ratio_matches_a_direct_partial_likelihood():
    draw = np.random.default_rng(3)
    cohort = np.repeat([config.PRE, config.PAN], 60)
    time = 0.02 + draw.exponential(np.where(cohort == config.PAN, 8.0, 14.0))  # continuous, so no ties
    event = draw.random(120) < 0.8
    frame = pd.DataFrame(
        {"Cohort": cohort, "Survival_Months": time, "Death_Flag": event.astype(int), "Age": 70.0, "Gender": "M", "Cancer_Type_Simple": "HCC"}
    )
    exposed, order = (cohort == config.PAN).astype(float), np.argsort(time)

    def negative_log_likelihood(beta):
        at_risk = np.cumsum(np.exp(beta * exposed[order])[::-1])[::-1]
        return -np.sum(event[order] * (beta * exposed[order] - np.log(at_risk)))

    expected = math.exp(optimize.minimize_scalar(negative_log_likelihood).x)
    ratio, low, high, _ = stats.cox_hazard_ratio(frame, stratify_by_type=False)
    assert ratio == pytest.approx(expected, rel=1e-4)
    assert low < ratio < high


def test_wilson_interval():
    p, low, high = stats.wilson(5, 10)
    assert (p, round(low, 4), round(high, 4)) == (0.5, 0.2366, 0.7634)


def test_newcombe_matches_published_worked_example():
    # Newcombe 1998, method 10: 56/70 against 48/80, difference 0.200 (0.052 to 0.334).
    diff, low, high = stats.newcombe_diff(48, 80, 56, 70)
    assert (round(diff, 3), round(low, 3), round(high, 3)) == (0.2, 0.052, 0.334)


def test_rate_ratio_of_equal_counts_is_one():
    ratio, low, high, p = stats.rate_ratio(100, 100)
    assert ratio == 1 and low < 1 < high and p == pytest.approx(1)


def test_chi_square_matches_scipy_for_large_counts():
    table = np.array([[30, 40], [45, 25]])
    p, _, method = stats.chi_square(table)
    assert p == pytest.approx(scipy_stats.chi2_contingency(table, correction=False).pvalue)
    assert method == "Pearson chi-square"


def test_chi_square_uses_monte_carlo_for_small_counts_and_repeats():
    table = np.array([[2, 19, 12, 42], [0, 3, 8, 53]])
    first = stats.chi_square(table)
    assert "Monte Carlo" in first[2] and first == stats.chi_square(table)


def test_kaplan_meier_matches_scipy():
    curve = scipy_stats.ecdf(scipy_stats.CensoredData.right_censored(TIME, ~EVENT)).sf
    expected = curve.quantiles[curve.probabilities <= 0.5 + 1e-9][0]
    assert stats.km_median(TIME, EVENT)[0] == pytest.approx(expected)


def test_median_is_first_time_at_or_below_half():
    time, event = np.array([1.0, 2.0, 3.0, 4.0]), np.ones(4, dtype=bool)
    assert stats.km_median(time, event)[0] == 2.0


def test_median_not_reached_is_nan():
    time, event = np.arange(1.0, 11.0), np.array([True] + [False] * 9)
    assert math.isnan(stats.km_median(time, event)[0])


def test_log_rank_matches_scipy():
    a, b = (scipy_stats.CensoredData.right_censored(TIME[GROUP == g], ~EVENT[GROUP == g]) for g in "ab")
    assert stats.log_rank(TIME, EVENT, GROUP) == pytest.approx(scipy_stats.logrank(a, b).pvalue, rel=1e-6)


def test_survival_is_exact_without_early_censoring():
    time = np.array([1, 5, 10, 12, 15], dtype=float)
    event = np.array([True, True, False, True, False])
    result = stats.survival_at(time, event, 9)
    assert result["exact"] and (result["k"], result["n"]) == (3, 5)


def test_survival_uses_kaplan_meier_with_early_censoring():
    time = np.array([1, 2, 10, 12], dtype=float)
    event = np.array([True, False, False, True])
    result = stats.survival_at(time, event, 9)
    assert not result["exact"] and result["value"] == pytest.approx(0.75)


def test_restricted_mean_without_censoring_is_mean_of_truncated_times():
    time = TIME.copy()
    mean, se = stats.rmst(time, np.ones_like(time, dtype=bool), 9)
    truncated = np.minimum(time, 9)
    assert mean == pytest.approx(truncated.mean())
    assert se == pytest.approx(truncated.std() / math.sqrt(len(time)), rel=1e-6)


def test_holm_adjustment():
    adjusted = stats.holm([0.01, float("nan"), 0.04, 0.03])
    assert math.isnan(adjusted[1])
    assert [adjusted[0], adjusted[2], adjusted[3]] == pytest.approx([0.03, 0.06, 0.06])
