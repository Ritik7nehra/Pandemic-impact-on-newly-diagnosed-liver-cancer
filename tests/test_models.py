"""The R cross-check, the logistic models, the design calculations and the simulated trial."""
import numpy as np
import pandas as pd
import pytest

from plc import config, crosscheck, models, power

# R cross-check -------------------------------------------------------------


@pytest.fixture(scope="module")
def r_results():
    return crosscheck.read(crosscheck.COMMITTED)


@pytest.fixture(scope="module")
def python_results(study):
    return crosscheck.python_values(study)


def test_r_and_python_agree(r_results, python_results):
    result = crosscheck.compare(r_results, python_results)
    assert set(result["section"]) == {"km", "logrank", "cox", "logistic"}
    assert result[~result["ok"]].empty, result[~result["ok"]].to_string()


def test_crosscheck_reports_a_changed_or_missing_value(r_results, python_results):
    changed = r_results.copy()
    hr = changed.index[(changed["section"] == "cox") & (changed["statistic"] == "hr")][0]
    changed.loc[hr, "value"] *= 1.001
    assert (~crosscheck.compare(changed, python_results)["ok"]).sum() == 1

    missing = dict(python_results)
    del missing[("logrank", "HCC", "Change", "p")]
    assert (~crosscheck.compare(r_results, missing)["ok"]).sum() == 1
    assert (~crosscheck.compare(r_results.drop(index=hr), python_results)["ok"]).sum() == 1


def test_a_new_r_run_must_match_the_committed_one(r_results):
    assert crosscheck.same_r_results(r_results, r_results.copy())
    changed = r_results.copy()
    ph = changed.index[changed["section"] == "ph"][0]
    changed.loc[ph, "value"] += 0.01
    assert not crosscheck.same_r_results(r_results, changed)


def test_proportional_hazards_is_tested_for_every_cox_model(r_results):
    ph = r_results[(r_results["section"] == "ph") & (r_results["statistic"] == "GLOBAL_p")]
    assert set(zip(ph["population"], ph["group"], strict=True)) == {(p, m) for p in config.POPULATIONS for m in ("M21", "M22")}


def test_hazards_verdict_reports_a_violation(r_results):
    assert "No test gave p below 0.05" in models._hazards_section(r_results)
    violated = r_results.copy()
    row = violated.index[(violated["section"] == "ph") & (violated["statistic"] == "pandemic_p")][0]
    violated.loc[row, "value"] = 0.01
    assert "At least one test gave p below 0.05" in models._hazards_section(violated)


# Models ---------------------------------------------------------------------


def test_statistics_report_is_up_to_date():
    assert models.main(["--check"]) == 0


def test_report_check_allows_rounding_noise_only():
    assert models.same_report("c 0.90, 12 patients", "c 0.91, 12 patients")
    assert not models.same_report("c 0.90", "c 0.95")
    assert not models.same_report("12 patients", "13 patients")
    assert not models.same_report("No test gave", "At least one test gave")


def test_c_statistic_matches_counting_pairs():
    rng = np.random.default_rng(1)
    y, p = rng.integers(0, 2, 60).astype(float), rng.integers(0, 6, 60) / 5  # with ties
    pairs = [(a > b) + 0.5 * (a == b) for a in p[y == 1] for b in p[y == 0]]
    assert models.c_statistic(y, p) == pytest.approx(np.mean(pairs))


def test_bootstrap_removes_optimism_from_predictors_that_mean_nothing():
    rng = np.random.default_rng(3)
    x = pd.DataFrame(rng.normal(size=(120, 8)), columns=[f"noise{i}" for i in range(8)])
    x.insert(0, models.INTERCEPT, 1.0)
    model = models.Model("noise", "Noise", "a coin toss", x, rng.integers(0, 2, 120).astype(float), 0)
    result = models.validate(model, repeats=200)
    assert result["apparent"]["c"] > 0.55
    assert result["corrected"]["c"] < result["apparent"]["c"] - 0.03
    assert result["corrected"]["slope"] < 0.7
    assert result["corrected"]["brier"] > result["apparent"]["brier"]


def test_death_model_leaves_out_unknown_outcomes(clean):
    frame = clean.copy()
    row = frame.index[(frame["Cancer_Type_Simple"] == "HCC") & frame["HCC_BCLC_Stage"].notna()][0]
    before = models.death_model(frame)
    frame.loc[row, ["Survival_Months", "Death_Flag"]] = [2.0, 0]  # alive, but followed for under 9 months
    after = models.death_model(frame)
    assert len(after.y) == len(before.y) - 1 and after.excluded == before.excluded + 1


def test_models_match_the_stated_size_limits(study):
    death = models.death_model(study)
    assert len(death.x.columns) - 1 <= 10 and death.y.sum() == 119 and len(death.y) == 310
    assert models.validate(death, repeats=100)["used"] >= 98  # nearly every resample can be fitted


def test_risk_fifths_hide_small_counts(study):
    table = models.fifths(models.death_model(study))
    shown = table[~table["hidden"]]
    for count in pd.concat([shown["events"], shown["n"] - shown["events"]]):
        assert count == 0 or count >= config.SMALL_CELL
    assert table["hidden"].sum() != 1


# Design calculations --------------------------------------------------------


def test_detectable_difference_has_the_target_power():
    for sign in (1, -1):
        d = power.detectable_difference(0.4, 190, 120, sign)
        assert power.power_two_proportions(0.4, 0.4 + sign * d, 190, 120) == pytest.approx(power.POWER, abs=1e-6)
    assert np.isnan(power.detectable_difference(0.99, 20, 20, 1))


def test_detectable_hazard_ratio_matches_the_textbook_event_count():
    # 80% power for a hazard ratio of 0.7 with equal arms needs about 247 events.
    assert 1 / power.detectable_hazard_ratio(247, 100, 100) == pytest.approx(0.70, abs=0.002)
    assert power.detectable_hazard_ratio(100, 100, 100) > power.detectable_hazard_ratio(300, 100, 100)


def test_trial_sample_size_gives_the_target_power_and_false_positive_rate():
    n = power.sample_size_two_proportions(0.6, 0.7)
    assert n == 356 and power.inflate_for_dropout(n, 0.10) == 396
    assert power.power_two_proportions(0.6, 0.7, n, n) >= 0.80 > power.power_two_proportions(0.6, 0.7, n - 5, n - 5)
    assert power.rejection_rate(n, 0.6, 0.7) == pytest.approx(0.80, abs=0.015)
    assert power.rejection_rate(n, 0.6, 0.6) == pytest.approx(0.05, abs=0.007)


def test_simulated_trial_is_reproducible_and_checks_the_allocation():
    one = power.simulate_trial(396, 0.6, 0.7, 0.1)
    assert one == power.simulate_trial(396, 0.6, 0.7, 0.1)
    assert sum(one["assigned"]) == 792 and all(a <= b for a, b in zip(one["analysed"], one["assigned"], strict=True))
    assert one["ratio_check_p"] > 0.001 and one["low"] < one["difference"] < one["high"]


def test_protocol_states_the_computed_sample_size_and_that_it_is_hypothetical():
    text = (config.ROOT / "docs" / "experiment_protocol.md").read_text(encoding="utf-8")
    needed = power.sample_size_two_proportions(power.TRIAL_CONTROL, power.TRIAL_TREATMENT)
    randomised = power.inflate_for_dropout(needed, power.TRIAL_DROPOUT)
    assert f"**{needed} patients per arm**" in text and f"**{randomised} randomised per arm**" in text
    assert "This trial has not been run" in text
