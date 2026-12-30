import pandas as pd
import pytest

from plc import quality, transform


def by_id(checks):
    return {c.check_id: c for c in checks}


def test_synthetic_data_has_no_errors(raw, clean):
    checks = quality.run_checks(raw) + quality.reconcile(raw, clean)
    quality.raise_on_errors(checks)


@pytest.mark.parametrize(
    "column, value, check_id",
    [("Mode_Presentation", "Walk-in", "DQ03"), ("Age", "seventy", "DQ04"), ("Alive_Dead", None, "DQ05")],
)
def test_bad_values_stop_the_pipeline(raw, column, value, check_id):
    bad = raw.copy().astype("object")
    bad.loc[0, column] = value
    checks = quality.run_checks(bad)
    assert by_id(checks)[check_id].affected == 1
    with pytest.raises(ValueError, match=check_id):
        quality.raise_on_errors(checks)


def test_out_of_range_and_duplicates_are_warnings(raw):
    bad = pd.concat([raw, raw.iloc[[0]]], ignore_index=True)
    bad.loc[1, "Size"] = 900
    checks = by_id(quality.run_checks(bad))
    assert checks["DQ06"].affected == 1
    assert checks["DQ07"].affected == 1
    quality.raise_on_errors(list(checks.values()))


def test_missing_column_short_circuits(raw):
    checks = quality.run_checks(raw.drop(columns="Age"))
    assert by_id(checks)["DQ01"].affected == 1
    assert "DQ03" not in by_id(checks)


def test_follow_up_check_finds_a_short_follow_up(raw):
    bad = raw.copy()
    alive = bad.index[bad["Alive_Dead"] == "Alive"]
    before = by_id(quality.run_checks(bad))["DQ12"].affected
    bad.loc[alive[0], "Survival_fromMDM"] = 1.0
    assert by_id(quality.run_checks(bad))["DQ12"].affected == before + 1


def test_reconciliation_detects_altered_values(raw):
    altered = transform.prepare_dataframe(raw)
    altered.loc[0, "Age"] += 1
    assert by_id(quality.reconcile(raw, altered))["RC02"].affected == 1


def test_reconciliation_detects_dropped_rows(raw, clean):
    assert by_id(quality.reconcile(raw, clean.iloc[1:]))["RC01"].affected == 1


def test_prior_cirrhosis_without_cirrhosis_is_flagged(raw):
    before = by_id(quality.run_checks(raw))["DQ13"].affected
    bad = raw.copy()
    row = bad.index[bad["Cirrhosis"].eq("N") & bad["Prev_known_cirrhosis"].eq("N")][0]
    bad.loc[row, "Prev_known_cirrhosis"] = "Y"
    assert by_id(quality.run_checks(bad))["DQ13"].affected == before + 1
