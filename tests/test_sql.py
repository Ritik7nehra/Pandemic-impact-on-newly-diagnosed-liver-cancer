"""The SQL examples must agree with the Python metrics."""
import sqlite3

import pandas as pd
import pytest

from plc import mart, metrics

QUERIES = {
    "m01_referrals": ("M01", "cases"),
    "m02_symptomatic_pct": ("M02", "percent"),
    "m13_supportive_care_pct": ("M13", "percent"),
    "m06_median_tumour_size": ("M06", "median_mm"),
    "m17_nine_month_survival_pct": ("M17", "percent"),
}


@pytest.fixture(scope="module")
def database(clean):
    connection = sqlite3.connect(":memory:")
    mart.build_database(clean, connection)
    yield connection
    connection.close()


def test_every_query_is_tested():
    assert set(mart.named_queries()) == set(QUERIES)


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
