"""Read the source file and derive analysis fields. No records are dropped or imputed."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from plc import config
from plc.schema import RAW_FIELDS

ENCODINGS = ("utf-8", "cp1252", "latin1")


def read_csv_with_fallback(path: Path) -> pd.DataFrame:
    last_error: Exception | None = None
    for encoding in ENCODINGS:
        try:
            return pd.read_csv(path, encoding=encoding)
        except UnicodeDecodeError as exc:
            last_error = exc
    raise RuntimeError(f"Could not read {path}: {last_error}") from last_error


def normalise_text(raw: pd.DataFrame) -> pd.DataFrame:
    """Trim text, unify dashes and turn blank markers into missing values."""
    out = raw.copy()
    for col in out.columns:
        if not (pd.api.types.is_object_dtype(out[col]) or pd.api.types.is_string_dtype(out[col])):
            continue
        text = out[col].astype("string").str.strip()
        text = text.str.replace("\u2014", "-", regex=False).str.replace("\u2013", "-", regex=False)
        out[col] = text.mask(text.isin(["", "nan", "None", "NA"]))
    return out


def treatment_category(value: object) -> str:
    if pd.isna(value):
        return "Not recorded"
    return {
        "OLTx": "Curative intent",
        "Resection": "Curative intent",
        "Ablation": "Curative intent",
        "TACE": "Locoregional therapy",
        "SIRT": "Locoregional therapy",
        "Medical": "Systemic medical therapy",
        "Supportive care": "Supportive care",
    }.get(str(value).strip(), "Other / review")


def interval_flag(value: object) -> str:
    if pd.isna(value):
        return "Missing"
    if float(value) < 0:
        return "Negative interval - review"
    if float(value) > 12:
        return ">12 months - review"
    return "Plausible"


def _banded(values: pd.Series, edges: list[float], labels: list[str]) -> pd.Series:
    bands = pd.cut(values, bins=[-np.inf, *edges, np.inf], labels=labels, right=False)
    return bands.astype("string").fillna("Unknown")


def prepare_dataframe(raw: pd.DataFrame) -> pd.DataFrame:
    missing = sorted({f.name for f in RAW_FIELDS} - set(raw.columns))
    if missing:
        raise ValueError(f"Input dataset is missing required columns: {', '.join(missing)}")

    out = normalise_text(raw)
    for field in RAW_FIELDS:
        if field.kind in ("integer", "number"):
            out[field.name] = pd.to_numeric(out[field.name], errors="coerce")

    labels = {"Prepandemic": config.PRE, "Pre-pandemic": config.PRE, "Pandemic": config.PAN}
    out["Cohort"] = out["Year"].map(labels).fillna("Unassigned")
    out["Cohort_Order"] = out["Cohort"].map({config.PRE: 1, config.PAN: 2}).fillna(99).astype(int)
    out["Month_Name"] = out["Month"].map(dict(enumerate(config.WINDOW_MONTHS, start=1))).fillna("Unknown")
    out["Month_Order"] = out["Month"]

    cancer = out["Cancer"].map({"Y": "HCC", "N": "ICC"})
    out["Cancer_Type"] = cancer.fillna("Review: cancer flag missing")
    out["Cancer_Type_Simple"] = cancer.fillna("Review")

    has_hcc = out["HCC_TNM_Stage"].notna() | out["HCC_BCLC_Stage"].notna()
    has_icc = out["ICC_TNM_Stage"].notna()
    agrees = ((cancer == "HCC") & has_hcc & ~has_icc) | ((cancer == "ICC") & has_icc & ~has_hcc)
    out["Staging_Check"] = np.where(agrees.fillna(False), "Consistent", "Review staging")

    out["Treatment_Category"] = out["Treatment_grps"].apply(treatment_category)
    stage = pd.Series("Review", index=out.index, dtype="object")
    for kind, column, label in (("HCC", "HCC_BCLC_Stage", "HCC BCLC"), ("ICC", "ICC_TNM_Stage", "ICC TNM")):
        rows = cancer == kind
        values = out.loc[rows, column]
        stage.loc[rows] = np.where(values.notna(), label + " " + values.fillna("").astype(str), f"{kind} stage not recorded")
    out["Stage_Group"] = stage

    out["Age_Group"] = _banded(out["Age"], [50, 60, 70, 80], ["<50", "50-59", "60-69", "70-79", "80+"])
    out["Tumour_Size_Group"] = _banded(out["Size"], [20, 50, 100], ["<20 mm", "20-49 mm", "50-99 mm", "100+ mm"])
    out["Alive_Flag"] = out["Alive_Dead"].eq("Alive").fillna(False).astype(int)
    out["Death_Flag"] = out["Alive_Dead"].eq("Dead").fillna(False).astype(int)
    out["Survival_Months"] = out["Survival_fromMDM"].clip(lower=0)
    out["Presentation_Context"] = out["Mode_Presentation"].fillna("Unknown")
    for source, target, yes, no in (
        ("Cirrhosis", "Has_Cirrhosis", "Cirrhosis", "No cirrhosis"),
        ("Bleed", "Has_Bleed", "Bleed", "No bleed"),
        ("Prev_known_cirrhosis", "Known_Cirrhosis_Before", "Known", "Not known"),
    ):
        out[target] = out[source].map({"Y": yes, "N": no}).fillna("Not recorded")
    # The source marks every ICC record as previously known cirrhosis, so the label is HCC only.
    out.loc[cancer.eq("ICC").fillna(False), "Known_Cirrhosis_Before"] = "Not recorded"
    out["Diagnosis_to_Treatment_Flag"] = out["Time_diagnosis_1st_Tx"].apply(interval_flag)
    return out


def load_analysis_frame(path: Path = config.RAW_PATH) -> pd.DataFrame:
    return prepare_dataframe(read_csv_with_fallback(path))
