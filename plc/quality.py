"""Schema, range, duplicate, consistency and reconciliation checks.

Every result is a count. No check reports a record or an identifier.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from plc import config
from plc.schema import RAW_FIELDS
from plc.transform import normalise_text


@dataclass(frozen=True)
class Check:
    check_id: str
    name: str
    severity: str  # "error" stops the pipeline, "warning" is reported
    affected: int
    note: str = ""

    @property
    def passed(self) -> bool:
        return self.affected == 0


def run_checks(raw: pd.DataFrame) -> list[Check]:
    """Validate a source-shaped frame before it is transformed."""
    expected = [f.name for f in RAW_FIELDS]
    missing = sorted(set(expected) - set(raw.columns))
    results = [
        Check("DQ01", "Required columns present", "error", len(missing), ", ".join(missing)),
        Check("DQ02", "No unexpected columns", "warning", len(set(raw.columns) - set(expected))),
    ]
    if missing:
        return results

    data = normalise_text(raw)
    bad_category = bad_number = out_of_range = absent = 0
    for field in RAW_FIELDS:
        values = data[field.name]
        if field.required_value:
            absent += int(values.isna().sum())
        present = values.dropna()
        if field.kind == "category":
            bad_category += int((~present.astype(str).isin(field.allowed)).sum())
        else:
            numbers = pd.to_numeric(present, errors="coerce")
            bad_number += int(numbers.isna().sum())
            if field.kind == "integer":
                bad_number += int((numbers.dropna() % 1 != 0).sum())
            out_of_range += int(((numbers < field.low) | (numbers > field.high)).sum())

    cancer = data["Cancer"]
    hcc_stage = data["HCC_TNM_Stage"].notna() | data["HCC_BCLC_Stage"].notna()
    icc_stage = data["ICC_TNM_Stage"].notna()
    conflicting = (cancer.eq("Y") & (icc_stage | ~hcc_stage)) | (cancer.eq("N") & (hcc_stage | ~icc_stage))
    finding_without_incidental = data["Type_of_incidental_finding"].notna() & data["Mode_Presentation"].ne("Incidental")
    adherence_without_programme = data["Surveillance_effectiveness"].notna() & data["Surveillance_programme"].ne("Y")
    time_on_supportive = data["Treatment_grps"].eq("Supportive care") & data["Time_MDM_1st_treatment"].notna()

    results += [
        Check("DQ03", "Category values are in the allowed list", "error", bad_category),
        Check("DQ04", "Numeric fields parse as numbers", "error", bad_number),
        Check("DQ05", "Required values are present", "error", absent),
        Check("DQ06", "Numbers are within plausible ranges", "warning", out_of_range, "Kept and flagged."),
        Check("DQ07", "No exact duplicate rows", "warning", int(data.duplicated().sum()), "No patient ID exists, so repeat patients cannot be detected."),
        Check("DQ08", "Staging agrees with cancer flag", "warning", int(conflicting.fillna(False).sum()), "Cancer flag is used."),
        Check("DQ09", "Incidental finding type only for incidental presentation", "warning", int(finding_without_incidental.fillna(False).sum())),
        Check("DQ10", "Surveillance adherence only for programme patients", "warning", int(adherence_without_programme.fillna(False).sum())),
        Check("DQ11", "No treatment waiting time on supportive care", "warning", int(time_on_supportive.fillna(False).sum())),
        Check("DQ12", "Follow-up of living patients matches the census date (within 1 month)", "warning",
              _follow_up_mismatches(data), "Possible early loss to follow-up or date error."),
        Check("DQ13", "Cirrhosis known before diagnosis only where cirrhosis is recorded", "warning",
              int((data["Prev_known_cirrhosis"].eq("Y").fillna(False) & ~data["Cirrhosis"].eq("Y").fillna(False)).sum()),
              "The derived label is left blank for ICC. Not used in any metric."),
    ]
    return results


def _follow_up_mismatches(data: pd.DataFrame) -> int:
    """Living patients should have been followed from their window month to the census date."""
    month = pd.to_numeric(data["Month"], errors="coerce")
    first_year = data["Year"].map({"Prepandemic": 2019, "Pre-pandemic": 2019, "Pandemic": 2020})
    usable = month.between(1, 12) & first_year.notna() & data["Alive_Dead"].eq("Alive").fillna(False)
    if not usable.any():
        return 0
    month, first_year = month[usable].astype(int), first_year[usable].astype(int)
    mid_month = pd.to_datetime(
        {"year": first_year + (month > 10), "month": (month + 1) % 12 + 1, "day": 15}
    )
    expected = (pd.Timestamp(config.CENSUS_DATE) - mid_month).dt.days / 30.4375
    observed = pd.to_numeric(data.loc[usable, "Survival_fromMDM"], errors="coerce")
    return int(((observed - expected).abs() > 1).sum())


def reconcile(raw: pd.DataFrame, clean: pd.DataFrame) -> list[Check]:
    """Confirm the derived frame neither lost nor altered source information."""
    data = normalise_text(raw)
    changed_columns = 0
    for field in RAW_FIELDS:
        before, after = data[field.name], clean[field.name]
        if field.kind != "category":
            before, after = pd.to_numeric(before, errors="coerce"), pd.to_numeric(after, errors="coerce")
        changed_columns += not before.reset_index(drop=True).astype("string").equals(after.reset_index(drop=True).astype("string"))

    cohort_source = data["Year"].replace({"Prepandemic": config.PRE}).value_counts().to_dict()
    cohort_derived = clean["Cohort"].value_counts().to_dict()
    partitions = ("Cohort", "Cancer_Type_Simple", "Treatment_Category", "Age_Group", "Tumour_Size_Group", "Stage_Group")
    incomplete = sum(int(clean[column].isna().sum()) for column in partitions)
    status = int((clean["Alive_Flag"] + clean["Death_Flag"] != 1).sum())
    return [
        Check("RC01", "Row count is unchanged", "error", abs(len(raw) - len(clean))),
        Check("RC02", "Source column values are unchanged", "error", int(changed_columns)),
        Check("RC03", "Cohort totals match the source labels", "error", int(cohort_source != cohort_derived)),
        Check("RC04", "Every record has each derived category", "error", incomplete),
        Check("RC05", "Each record is either alive or dead", "error", status),
    ]


def raise_on_errors(checks: list[Check]) -> None:
    failed = [f"{c.check_id} {c.name} ({c.affected})" for c in checks if c.severity == "error" and not c.passed]
    if failed:
        raise ValueError("Data quality errors: " + "; ".join(failed))


def missingness(clean: pd.DataFrame) -> pd.DataFrame:
    """Share of missing source values overall and by cancer type."""
    rows = []
    for field in RAW_FIELDS:
        row = {"column": field.name, "All PLC": clean[field.name].isna().mean() * 100}
        for kind in config.CANCER_TYPES:
            subset = clean[clean["Cancer_Type_Simple"] == kind]
            row[kind] = subset[field.name].isna().mean() * 100 if len(subset) else float("nan")
        rows.append(row)
    return pd.DataFrame(rows).sort_values(["All PLC", "column"], ascending=[False, True]).reset_index(drop=True)
