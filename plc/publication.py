"""Compare computed aggregates with those printed in Geh et al. 2022."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from plc import config, metrics, stats

PUBLISHED_PATH = config.ROOT / "reference" / "published_values.csv"
# Stands in for a count the paper prints but this repository does not repeat: one from 1 to 4, or one that
# would let such a count be worked out.
HIDDEN = "hidden"

# Fields that are only meaningful for one presentation route.
APPLIES_TO = {
    "Type_of_incidental_finding": "Incidental",
    "Mode_of_surveillance_detection": "Surveillance",
}

# Reasons checked by hand. Anything not listed is reported as unexplained.
KNOWN_DIFFERENCES = {
    ("p_value", "M09", "HCC"): "The stage counts printed in the paper's Table 1 also give 0.43, so the printed 0.19 does not follow from them.",
    ("p_value", "M07", "HCC"): "Paper used an unpaired (pooled) t-test; this project uses Welch.",
    ("p_value", "M11", "HCC"): "Paper used Pearson chi-square; this project uses Fisher's exact test.",
    ("p_value", "M10", "HCC"): "Monte Carlo sampling variation.",
    ("p_value", "M05", "ICC"): "Monte Carlo sampling variation and the one-record difference in ICC presentation.",
}


def _compute(df: pd.DataFrame, table: pd.DataFrame, row) -> float:
    if row.measure == "p_value":
        return float(metrics.get(table, row.level, row.population, metrics.CHANGE)["p_value"])
    subset = df[df["Cancer_Type_Simple"] == row.population]
    if row.cohort != "Both":
        subset = subset[subset["Cohort"] == row.cohort]
    kind, _, column = row.measure.partition(":")
    if kind == "n":
        return float(len(subset))
    if kind == "count":
        if column in APPLIES_TO:
            subset = subset[subset["Mode_Presentation"] == APPLIES_TO[column]]
        values = subset[column]
        if pd.api.types.is_numeric_dtype(values):
            return float(values.isin([float(v) for v in row.level.split("|")]).sum())
        return float(values.isin(row.level.split("|")).sum())
    if kind == "median":
        return float(subset[column].median())
    if kind == "mean":
        return float(subset[column].mean())
    if kind == "median_wait":
        wait = subset.loc[subset["Treatment_grps"].notna() & subset["Treatment_grps"].ne("Supportive care"), "Time_MDM_1st_treatment"]
        return float(wait[wait >= 0].median())
    if kind == "km_median":
        if column:
            subset = subset[subset[column].eq(row.level).fillna(False)]
        return stats.km_median(subset["Survival_Months"].to_numpy(float), subset["Death_Flag"].to_numpy(bool))[0]
    raise ValueError(f"Unknown measure: {row.measure}")


def reconcile_published(df: pd.DataFrame, table: pd.DataFrame, path: Path = PUBLISHED_PATH) -> pd.DataFrame:
    published = pd.read_csv(path, dtype={"level": str, "published": str}, keep_default_na=False)
    hidden = published["published"].eq(HIDDEN)
    printed = pd.to_numeric(published["published"].mask(hidden)).to_numpy(float)
    computed = np.array([np.nan if skip else _compute(df, table, row) for row, skip in zip(published.itertuples(), hidden, strict=True)])
    out = published.drop(columns="tolerance")
    out["published"] = pd.Series(printed, dtype=object).mask(hidden, HIDDEN)
    out["computed"] = pd.Series(computed.round(3), dtype=object).mask(hidden, HIDDEN)
    matches = np.abs(computed - printed) <= published["tolerance"].to_numpy(float) + 1e-9
    out["status"] = np.select([hidden, matches], [HIDDEN, "match"], "differs")
    out["explanation"] = [
        "" if ok or skip else KNOWN_DIFFERENCES.get((row.measure, row.level, row.population), "Unexplained.")
        for ok, skip, row in zip(matches, hidden, published.itertuples(), strict=True)
    ]
    return out
