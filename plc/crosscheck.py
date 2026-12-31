"""Compare the Python results with the ones r/crosscheck.R computed from the same source file.

    python -m plc.crosscheck                   # against the committed R results
    python -m plc.crosscheck build/fresh.csv   # against a new R run, which must also match the committed one
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from plc import config, stats

COMMITTED = config.ROOT / "reports" / "r_crosscheck.csv"
KEY = ["section", "population", "group", "statistic"]

# (section, statistic) -> (kind, limit). "abs" is a difference, "rel" a share of the R value.
TOLERANCES = {
    ("km", "median"): ("abs", 1e-6),
    ("km", "median_low"): ("abs", 1e-6),
    ("km", "median_high"): ("abs", 1e-6),
    ("km", "survival_6"): ("abs", 1e-8),
    ("km", "survival_9"): ("abs", 1e-8),
    ("km", "rmst_9"): ("abs", 1e-6),
    ("km", "rmst_9_se"): ("abs", 1e-6),
    ("logrank", "p"): ("abs", 1e-6),
    ("cox", "hr"): ("rel", 1e-5),
    ("cox", "low"): ("rel", 1e-5),
    ("cox", "high"): ("rel", 1e-5),
    ("cox", "p"): ("abs", 1e-5),
    ("logistic", "coef"): ("abs", 1e-5),
    ("logistic", "se"): ("abs", 1e-5),
    ("logistic", "n"): ("abs", 0.0),
    ("logistic", "events"): ("abs", 0.0),
}
TOLERANCE_TEXT = {
    "km": "Within 0.000001; survival proportions within 0.00000001",
    "logrank": "p within 0.000001",
    "cox": "Hazard ratio and limits within 0.001%; p within 0.00001",
    "logistic": "Coefficients and standard errors within 0.00001; counts exact",
}


def read(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype={"section": str, "population": str, "group": str, "statistic": str})


def python_values(df: pd.DataFrame) -> dict[tuple[str, str, str, str], float]:
    """The same quantities, from the functions the reports and dashboard use."""
    from plc import models  # models imports this module for its report

    out: dict[tuple[str, str, str, str], float] = {}
    for population in config.POPULATIONS:
        frame = df if population == "All PLC" else df[df["Cancer_Type_Simple"] == population]
        for cohort in config.COHORTS:
            one = frame[frame["Cohort"] == cohort]
            time, event = one["Survival_Months"].to_numpy(float), one["Death_Flag"].to_numpy(bool)
            values = dict(zip(("median", "median_low", "median_high"), stats.km_median(time, event), strict=True))
            for month in (6, 9):
                values[f"survival_{month}"] = stats.survival_at(time, event, month)["value"]
            values["rmst_9"], values["rmst_9_se"] = stats.rmst(time, event, 9)
            out.update({("km", population, cohort, name): value for name, value in values.items()})

        out[("logrank", population, "Change", "p")] = stats.log_rank(
            frame["Survival_Months"].to_numpy(float), frame["Death_Flag"].to_numpy(int), frame["Cohort"].to_numpy()
        )
        for model, truncate in (("M21", None), ("M22", 9.0)):
            result = stats.cox_hazard_ratio(frame, stratify_by_type=population == "All PLC", truncate=truncate)
            out.update({("cox", population, model, name): value for name, value in zip(("hr", "low", "high", "p"), result, strict=True)})

    for model in (models.symptomatic_model(df), models.death_model(df)):
        result = models.fit(model.x, model.y)
        for term, coefficient, error in zip(model.x.columns, result.params, result.bse, strict=True):
            out[("logistic", model.key, term, "coef")] = float(coefficient)
            out[("logistic", model.key, term, "se")] = float(error)
        out[("logistic", model.key, "model", "n")] = float(len(model.y))
        out[("logistic", model.key, "model", "events")] = float(model.y.sum())
    return out


def _agrees(a: float, b: float, kind: str, limit: float) -> bool:
    if math.isnan(a) or math.isnan(b):
        return math.isnan(a) and math.isnan(b)
    return abs(a - b) <= (limit * abs(b) if kind == "rel" else limit)


def compare(r: pd.DataFrame, python: dict) -> pd.DataFrame:
    """One row per value. A value that only one side has counts as a disagreement."""
    theirs = {tuple(row[:4]): float(row[4]) for row in r[KEY + ["value"]].itertuples(index=False, name=None) if row[0] != "ph"}
    rows = []
    for key in list(theirs) + [k for k in python if k not in theirs]:
        kind, limit = TOLERANCES[(key[0], key[3])]
        a, b = python.get(key, np.nan), theirs.get(key, np.nan)
        rows.append(
            {
                **dict(zip(KEY, key, strict=True)),
                "python": a,
                "r": b,
                "ok": key in theirs and key in python and _agrees(a, b, kind, limit),
            }
        )
    return pd.DataFrame(rows)


def same_r_results(a: pd.DataFrame, b: pd.DataFrame) -> bool:
    """Two R runs agree, proportional-hazards tests included."""
    return a[KEY].equals(b[KEY]) and bool(np.allclose(a["value"].to_numpy(float), b["value"].to_numpy(float), rtol=1e-6, atol=1e-8, equal_nan=True))


def main(argv: list[str] | None = None) -> int:
    from plc import transform

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("results", type=Path, nargs="?", default=COMMITTED)
    args = parser.parse_args(argv)
    r = read(args.results)
    result = compare(r, python_values(transform.load_analysis_frame()))
    wrong = result[~result["ok"]]
    print(f"Compared {len(result)} values: {len(result) - len(wrong)} agree, {len(wrong)} do not.")
    if len(wrong):
        print(wrong.drop(columns="ok").to_string(index=False))
    stale = args.results.resolve() != COMMITTED.resolve() and not same_r_results(r, read(COMMITTED))
    if stale:
        print(f"The committed {COMMITTED.name} differs from this R run. Rerun r/crosscheck.R and commit it.")
    return 1 if len(wrong) or stale else 0


if __name__ == "__main__":
    sys.exit(main())
