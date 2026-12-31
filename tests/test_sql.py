"""The SQL examples must agree with the Python metrics."""
import sqlite3

import pandas as pd
import pytest

from plc import mart, metrics, synthetic, transform

QUERIES = {
    "m01_referrals": ("M01", "cases"),
    "m02_symptomatic_pct": ("M02", "percent"),
    "m13_supportive_care_pct": ("M13", "percent"),
    "m06_median_tumour_size": ("M06", "median_mm"),
    "m17_nine_month_survival_pct": ("M17", "percent"),
}
ANALYSIS_QUERIES = {"a01_monthly_referrals", "a02_treatment_ranking", "a03_change_by_cancer_type"}


@pytest.fixture(scope="module")
def database(clean):
    connection = sqlite3.connect(":memory:")
    mart.build_database(clean, connection)
    yield connection
    connection.close()


def test_every_query_is_tested():
    assert set(mart.named_queries()) == set(QUERIES) | ANALYSIS_QUERIES


@pytest.mark.parametrize("name", list(QUERIES))
def test_query_matches_python(database, table, name):
    metric_id, column = QUERIES[name]
    result = pd.read_sql_query(mart.named_queries()[name], database)
    assert len(result) == 4
    for row in result.to_dict("records"):
        expected = metrics.get(table, metric_id, row["cancer_type"], row["cohort"])["value"]
        assert row[column] == pytest.approx(expected)
    if "censored_before_horizon" in result:
        assert not result["censored_before_horizon"].any()


def test_fact_table_keeps_every_record(database, clean):
    assert database.execute("SELECT COUNT(*) FROM fact_referral").fetchone()[0] == len(clean)


def run(connection, name):
    return pd.read_sql_query(mart.named_queries()[name], connection)


def test_monthly_referrals_match_pandas(database, clean):
    result = run(database, "a01_monthly_referrals")
    expected = clean.groupby(["Cohort_Order", "Month"]).size()
    assert result["cases"].tolist() == expected.tolist()
    assert result["running_total"].tolist() == expected.groupby(level=0).cumsum().tolist()
    later = result[result["cohort"] == "Pandemic"]
    assert later["change_on_year_before"].tolist() == (expected.loc[2] - expected.loc[1]).tolist()


def test_treatment_ranking_counts_every_record(database, clean):
    result = run(database, "a02_treatment_ranking")
    assert result["cases"].sum() == len(clean)
    for _, rows in result.groupby("cohort"):
        assert rows["position"].tolist() == rows["cases"].rank(method="min", ascending=False).tolist()


def test_change_by_cancer_type_matches_m01(database, table):
    for row in run(database, "a03_change_by_cancer_type").to_dict("records"):
        assert row["pre_pandemic"] == metrics.get(table, "M01", row["cancer_type"], "Pre-pandemic")["value"]
        assert row["pandemic"] == metrics.get(table, "M01", row["cancer_type"], "Pandemic")["value"]


def test_analysis_queries_hide_small_counts():
    small = transform.prepare_dataframe(synthetic.generate(rows=70, seed=3))
    connection = sqlite3.connect(":memory:")
    mart.build_database(small, connection)
    monthly, ranking = run(connection, "a01_monthly_referrals"), run(connection, "a02_treatment_ranking")
    connection.close()

    assert monthly["cases"].isna().any(), "the fixture must contain a month under 5"
    for _, rows in monthly.groupby("cohort"):
        if rows["cases"].isna().any():
            assert rows["running_total"].isna().all()
    assert not (monthly["cases"].dropna() < 5).any()

    assert ranking["cases"].isna().any(), "the fixture must contain a category under 5"
    assert not (ranking["cases"].dropna() < 5).any()
    for _, rows in ranking.groupby("cohort"):
        assert rows["cases"].isna().sum() != 1
