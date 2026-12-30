import numpy as np
import pandas as pd
import pytest

from plc import config, metrics, privacy

PRE, PAN = config.PRE, config.PAN


def test_every_metric_is_computed_for_its_populations(table):
    computed = set(zip(table["metric_id"], table["population"], strict=True))
    declared = {(m.metric_id, p) for m in metrics.CATALOGUE for p in m.populations}
    assert computed == declared


def test_referrals_add_up(clean, table):
    for cohort in config.COHORTS:
        parts = sum(metrics.get(table, "M01", pop, cohort)["value"] for pop in config.CANCER_TYPES)
        assert parts == metrics.get(table, "M01", "All PLC", cohort)["value"] == (clean["Cohort"] == cohort).sum()


def test_presentation_shares_total_100(table):
    for pop in config.POPULATIONS:
        for cohort in config.COHORTS:
            total = sum(metrics.get(table, m, pop, cohort)["value"] for m in ("M02", "M03", "M04"))
            assert total == pytest.approx(100)


def cell(metric_id, cohort, numerator, denominator):
    return {
        "metric_id": metric_id, "population": "ICC", "cohort": cohort, "value": 1.0, "ci_low": 0.0, "ci_high": 2.0,
        "numerator": numerator, "denominator": denominator, "p_value": np.nan, "p_holm": np.nan, "suppressed": False,
    }


@pytest.mark.parametrize("numerator, denominator, hidden", [(0, 60, False), (4, 60, True), (5, 60, False), (57, 60, True), (60, 60, False)])
def test_small_cells_and_small_complements_are_hidden(numerator, denominator, hidden):
    out = privacy.suppress_metrics(pd.DataFrame([cell("M11", PRE, numerator, denominator)]))
    assert bool(out.loc[0, "suppressed"]) is hidden
    assert np.isnan(out.loc[0, "value"]) == hidden


def test_second_cell_is_hidden_so_the_first_cannot_be_subtracted():
    rows = [cell("M02", PAN, 50, 64), cell("M03", PAN, 1, 64), cell("M04", PAN, 13, 64), cell("M02", metrics.CHANGE, np.nan, np.nan)]
    out = privacy.suppress_metrics(pd.DataFrame(rows)).set_index(["metric_id", "cohort"])
    assert out.loc[("M03", PAN), "suppressed"] and out.loc[("M04", PAN), "suppressed"]
    assert not out.loc[("M02", PAN), "suppressed"]


def test_change_row_is_hidden_when_a_cohort_is():
    rows = [cell("M11", PRE, 1, 190), cell("M11", PAN, 5, 120), cell("M11", metrics.CHANGE, np.nan, np.nan)]
    out = privacy.suppress_metrics(pd.DataFrame(rows))
    assert out["suppressed"].tolist() == [True, False, True]
    assert np.isnan(out.loc[2, "value"])


def test_suppressed_counts_hide_two_cells_per_row():
    out = privacy.suppress_counts(pd.DataFrame({"a": [50], "b": [2], "c": [9]}))
    assert out["a"].iloc[0] == 50 and out[["b", "c"]].isna().all().all()


def test_distribution_never_reports_a_small_count(clean):
    for column in ("Etiology", "HCC_BCLC_Stage", "Treatment_grps"):
        out = privacy.distribution(clean, column)
        assert not out["Cases"].between(1, config.SMALL_CELL - 1).any()
        assert out.groupby("Cohort")["Percent"].sum().tolist() == pytest.approx([100, 100])
