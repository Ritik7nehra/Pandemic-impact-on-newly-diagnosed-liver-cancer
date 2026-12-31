"""Regression tests on the published study data held in the repository (aggregates only)."""
import io

import pandas as pd
import pytest
from scipy.stats import chi2_contingency

import run_analysis
from plc import config, metrics, publication, quality, transform

PRE, PAN = config.PRE, config.PAN


def test_cohort_counts_match_the_paper(study_table):
    expected = {("All PLC", PRE): 266, ("All PLC", PAN): 184, ("HCC", PRE): 190, ("HCC", PAN): 120, ("ICC", PRE): 76, ("ICC", PAN): 64}
    for (pop, cohort), count in expected.items():
        assert metrics.get(study_table, "M01", pop, cohort)["value"] == count


def test_icc_survival_reproduces_the_paper(study_table):
    assert metrics.get(study_table, "M18", "ICC", PRE)["value"] == pytest.approx(11.4, abs=0.05)
    assert metrics.get(study_table, "M18", "ICC", PAN)["value"] == pytest.approx(4.7, abs=0.05)
    assert metrics.get(study_table, "M20", "ICC", metrics.CHANGE)["p_value"] == pytest.approx(0.028, abs=0.001)


def test_nobody_is_censored_before_the_nine_month_horizon(study):
    living = study[study["Death_Flag"] == 0]
    assert living["Survival_Months"].min() > 9


def test_published_reconciliation_does_not_get_worse(study, study_table):
    result = publication.reconcile_published(study, study_table)
    assert len(result) == 170
    assert (result["status"] == "differs").sum() <= 9
    assert (result["status"] == publication.HIDDEN).sum() == 38


def test_the_comparison_repeats_no_count_from_1_to_4(study, study_table):
    result = publication.reconcile_published(study, study_table)
    hidden = result["status"] == publication.HIDDEN
    assert (result.loc[hidden, ["published", "computed"]] == publication.HIDDEN).all().all()
    shown = result[result["measure"].str.startswith("count:") & ~hidden]
    for column in ("published", "computed"):
        assert not shown[column].astype(float).between(1, config.SMALL_CELL - 1).any()


def test_a_table_total_cannot_give_back_a_hidden_count(study):
    """Within one table and period, what is not shown is at least two counts adding up to 5 or more."""
    published = pd.read_csv(publication.PUBLISHED_PATH, dtype={"level": str, "published": str}, keep_default_na=False)
    counts = published[published["measure"].str.startswith("count:")]
    for (population, measure, cohort), table in counts.groupby(["population", "measure", "cohort"]):
        column = measure.partition(":")[2]
        rows = study[(study["Cancer_Type_Simple"] == population) & (study["Cohort"] == cohort)]
        if column in publication.APPLIES_TO:
            rows = rows[rows["Mode_Presentation"] == publication.APPLIES_TO[column]]
        values = rows[column].dropna()
        if pd.api.types.is_numeric_dtype(values):
            values = values.astype("Int64")
        shown = {level for row in table.itertuples() if row.published != publication.HIDDEN for level in row.level.split("|")}
        unseen = values.astype("string").value_counts().drop(labels=list(shown), errors="ignore")
        if (unseen < config.SMALL_CELL).any():
            assert len(unseen) >= 2 and unseen.sum() >= config.SMALL_CELL, (population, column, cohort)


def test_hcc_stage_p_value_does_not_follow_from_the_printed_counts(study):
    """HCC uses only figures printed in the paper. ICC is the control: there the two agree.

    Some ICC stage counts are small and not repeated in the repository, so ICC is counted from the data.
    """
    published = pd.read_csv(publication.PUBLISHED_PATH, dtype={"level": str, "published": str}, keep_default_na=False)
    printed = published[(published["measure"] == "p_value") & (published["level"] == "M09")].set_index("population")["published"].astype(float)
    hcc = published[published["measure"] == "count:HCC_TNM_Stage"].pivot(index="cohort", columns="level", values="published").astype(float)
    icc = study[study["Cancer_Type_Simple"] == "ICC"]
    for population, counts, from_counts, as_printed in (("HCC", hcc, 0.426, 0.192), ("ICC", pd.crosstab(icc["Cohort"], icc["ICC_TNM_Stage"]), 0.002, 0.002)):
        assert counts.shape == (2, 4)
        assert chi2_contingency(counts, correction=False).pvalue == pytest.approx(from_counts, abs=0.0005)
        assert printed[population] == as_printed


def test_committed_clean_file_matches_the_pipeline(study):
    committed = pd.read_csv(config.CLEAN_PATH)
    fresh = pd.read_csv(io.StringIO(study.to_csv(index=False)))
    pd.testing.assert_frame_equal(committed, fresh)


def test_committed_reports_are_up_to_date(tmp_path):
    run_analysis.build(config.RAW_PATH, tmp_path, compare_published=True)
    assert run_analysis.differences(tmp_path, config.ROOT) == []


def test_source_file_passes_all_error_checks(study):
    raw = transform.read_csv_with_fallback(config.RAW_PATH)
    quality.raise_on_errors(quality.run_checks(raw) + quality.reconcile(raw, study))
