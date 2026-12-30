import pandas as pd
import pytest

from plc import config, schema, transform


def one_row(raw, **changes):
    row = raw.iloc[[0]].copy().astype("object")
    for column, value in changes.items():
        row[column] = value
    return transform.prepare_dataframe(row).iloc[0]


@pytest.mark.parametrize("month, name", [(1, "Mar"), (10, "Dec"), (11, "Jan"), (12, "Feb")])
def test_month_is_study_window_month(raw, month, name):
    assert one_row(raw, Month=month)["Month_Name"] == name


def test_cancer_type_comes_from_flag_even_when_staging_disagrees(raw):
    row = one_row(raw, Cancer="N", HCC_BCLC_Stage="A", ICC_TNM_Stage=None)
    assert row["Cancer_Type_Simple"] == "ICC"
    assert row["Staging_Check"] == "Review staging"


def test_cohort_labels_are_standardised(raw):
    assert one_row(raw, Year="Prepandemic")["Cohort"] == config.PRE
    assert one_row(raw, Year="Pandemic")["Cohort"] == config.PAN


@pytest.mark.parametrize(
    "treatment, category",
    [("OLTx", "Curative intent"), ("TACE", "Locoregional therapy"), ("Medical", "Systemic medical therapy"),
     ("Supportive care", "Supportive care"), (None, "Not recorded"), ("Unknown drug", "Other / review")],
)
def test_treatment_category(treatment, category):
    assert transform.treatment_category(treatment) == category


@pytest.mark.parametrize("age, band", [(49, "<50"), (50, "50-59"), (79, "70-79"), (80, "80+")])
def test_age_bands(raw, age, band):
    assert one_row(raw, Age=age)["Age_Group"] == band


def test_negative_survival_is_zeroed_and_source_kept(raw):
    row = one_row(raw, Survival_fromMDM=-0.03)
    assert row["Survival_Months"] == 0
    assert row["Survival_fromMDM"] == -0.03


def test_no_rows_dropped_and_missing_values_stay_missing(raw, clean):
    assert len(clean) == len(raw)
    assert clean["Size"].isna().sum() == raw["Size"].isna().sum()


def test_text_is_trimmed_and_blank_markers_become_missing():
    out = transform.normalise_text(pd.DataFrame({"a": [" x\u2014y ", "NA", ""]}))
    assert out["a"].iloc[0] == "x-y"
    assert out["a"].iloc[1:].isna().all()


def test_missing_column_is_rejected(raw):
    with pytest.raises(ValueError, match="Survival_fromMDM"):
        transform.prepare_dataframe(raw.drop(columns="Survival_fromMDM"))


def test_dictionary_covers_every_output_column(clean):
    assert set(clean.columns) == set(schema.data_dictionary()["column"])


def test_prior_cirrhosis_label_is_blank_for_icc(raw):
    marked = raw.assign(Prev_known_cirrhosis="Y")
    out = transform.prepare_dataframe(marked)
    assert set(out.loc[out["Cancer_Type"] == "ICC", "Known_Cirrhosis_Before"]) == {"Not recorded"}
    assert set(out.loc[out["Cancer_Type"] == "HCC", "Known_Cirrhosis_Before"]) == {"Known"}
