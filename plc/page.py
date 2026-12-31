"""The aggregates behind the interactive static page.

Everything the page can show is computed here and passed through `plc.privacy`, because
the browser receives all of it whether or not a chart is on screen. Nothing per record
leaves this module.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd

from plc import charts, config, metrics, privacy, report, spc, stats

ALL, HCC, ICC = config.POPULATIONS
PRE, PAN = config.PRE, config.PAN
KEYS = {PRE: "pre", PAN: "post"}


@dataclass(frozen=True)
class Variable:
    """One breakdown chart. `only` names the cancer type for fields recorded for that type alone."""

    key: str
    title: str
    column: str
    order: tuple[str, ...]
    section: str
    metric_ids: tuple[str, ...] = ()
    only: str = ""
    note: str = ""


VARIABLES = (
    Variable("presentation", "How did patients come to attention?", "Mode_Presentation", ("Surveillance", "Incidental", "Symptomatic"),
             "diagnosis", ("M02", "M03", "M04", "M05")),
    Variable("size", "How large was the tumour?", "Tumour_Size_Group", ("<20 mm", "20-49 mm", "50-99 mm", "100+ mm", "Unknown"), "diagnosis", ("M06", "M07"),
             note="Largest recorded diameter."),
    Variable("bclc", "HCC stage (BCLC)", "BCLC", ("0-A", "B", "C", "D"), "diagnosis", ("M08", "M10"), only=HCC, note="Very early and early stage combined."),
    Variable("tnm", "ICC stage (TNM)", "ICC_TNM_Stage", ("I", "II", "III", "IV"), "diagnosis", ("M08", "M09"), only=ICC),
    Variable("programme", "In a surveillance programme?", "Programme", ("In programme", "Not in programme"), "surveillance", only=HCC),
    Variable("adherence", "Did scan attendance hold up?", "Surveillance_effectiveness", ("Consistent", "Inconsistent", "Missed"),
             "surveillance", ("M15",), only=HCC, note="Programme patients with attendance recorded."),
    Variable("detection", "Which test found the cancer?", "Mode_of_surveillance_detection", (), "surveillance", only=HCC, note="Cancers found by surveillance."),
    Variable("incidental", "Where were incidental cancers found?", "Type_of_incidental_finding", (), "surveillance", only=HCC, note="Cancers found incidentally."),
    Variable("treatment", "What was the first treatment?", "Treatment_Category", config.TREATMENT_CATEGORIES,
             "treatment", ("M12", "M13"), note="Curative intent means transplant, resection or ablation. Records with a treatment recorded."),
    Variable("age", "Age", "Age_Group", ("<50", "50-59", "60-69", "70-79", "80+"), "patients", ("M23",)),
    Variable("gender", "Gender", "Sex", ("Female", "Male"), "patients", ("M25",)),
    Variable("fitness", "Performance status (0 is fully active)", "Fitness", ("0", "1", "2", "3", "4"), "patients", ("M24",)),
    Variable("etiology", "Underlying liver disease", "Etiology", (), "patients", only=HCC),
    Variable("cirrhosis", "Cirrhosis", "Has_Cirrhosis", ("Cirrhosis", "No cirrhosis"), "patients", ("M26",), only=HCC),
)


def _number(value, digits: int = 4) -> float | None:
    """A JSON-safe number: hidden and undefined values become null."""
    if value is None or pd.isna(value) or math.isinf(float(value)):
        return None
    return round(float(value), digits)


def _count(value) -> int | None:
    return None if pd.isna(value) else int(value)


def _derived(df: pd.DataFrame) -> pd.DataFrame:
    """Display columns. Each is a relabelling of a prepared column."""
    return df.assign(
        BCLC=df["HCC_BCLC_Stage"].astype("string").replace({"0": "0-A", "A": "0-A"}),
        Programme=df["Surveillance_programme"].map({"Y": "In programme", "N": "Not in programme"}),
        Sex=df["Gender"].map({"F": "Female", "M": "Male"}),
        Fitness=df["PS"].astype("Int64").astype("string"),
    )


def _frame(df: pd.DataFrame, variable: Variable, population: str) -> pd.DataFrame:
    """The records a breakdown is a breakdown of."""
    frame = metrics.population(df, variable.only or population)
    if variable.key == "treatment":
        return frame[frame["Treatment_grps"].notna()]
    if variable.key == "adherence":
        return frame[(frame["Surveillance_programme"] == "Y") & frame["Surveillance_effectiveness"].notna()]
    if variable.key == "detection":
        return frame[frame["Mode_Presentation"] == "Surveillance"]
    if variable.key == "incidental":
        return frame[frame["Mode_Presentation"] == "Incidental"]
    return frame


def breakdown(df: pd.DataFrame, variable: Variable, population: str) -> dict:
    """Counts and shares by category and period. A null count is hidden; zero means none."""
    frame = _frame(df, variable, population)
    values = frame[variable.column].astype("string").fillna("Not recorded")
    present = set(values)
    categories = [c for c in variable.order if c in present] + sorted(present - set(variable.order))
    shown = privacy.distribution(frame, variable.column)
    out: dict = {"categories": categories}
    for cohort, key in KEYS.items():
        in_cohort = frame["Cohort"] == cohort
        total = int(in_cohort.sum())
        true = values[in_cohort].value_counts()
        rows = shown[shown["Cohort"] == cohort].set_index("Category")
        cells = []
        for category in categories:
            if category in rows.index:
                cells.append({"n": int(rows.loc[category, "Cases"]), "pct": _number(rows.loc[category, "Percent"])})
            elif category not in true.index:
                cells.append({"n": 0, "pct": 0.0})
            else:
                cells.append({"n": None, "pct": None})
        rest = rows["Percent"].get("Suppressed (small counts)")
        out[key] = {"total": total if total >= config.SMALL_CELL else None, "cells": cells, "rest": _number(rest)}
    return out


def _cell(table: pd.DataFrame, metric_id: str, population: str, cohort: str) -> dict | None:
    row = metrics.get(table, metric_id, population, cohort)
    if row["suppressed"] or pd.isna(row["value"]):
        return None
    return {"value": _number(row["value"]), "low": _number(row["ci_low"]), "high": _number(row["ci_high"])}


def metric_rows(table: pd.DataFrame) -> list[dict]:
    """Every metric for every population, as the page's table and cards read them."""
    rows = []
    for meta in metrics.CATALOGUE:
        for population in meta.populations:
            change = metrics.get(table, meta.metric_id, population, metrics.CHANGE)
            paired = meta.change_type not in ("association", "test only", "hazard ratio")
            rows.append(
                {
                    "id": meta.metric_id, "name": meta.name, "definition": meta.definition, "method": meta.method,
                    "unit": meta.unit, "population": population, "compares": meta.change_type,
                    "pre": _cell(table, meta.metric_id, population, PRE) if paired else None,
                    "post": _cell(table, meta.metric_id, population, PAN) if paired else None,
                    "change": _cell(table, meta.metric_id, population, metrics.CHANGE),
                    "p": _number(change["p_value"], 6), "pHolm": _number(change["p_holm"], 6),
                    "hidden": bool(change["suppressed"]),
                }
            )
    return rows


def _quarter_counts(frame: pd.DataFrame) -> pd.DataFrame:
    quarters = (frame["Month_Order"].astype(int) - 1) // 3
    return pd.crosstab(frame["Cohort"], quarters).reindex(index=list(config.COHORTS), columns=range(4), fill_value=0)


def referrals_over_time(df: pd.DataFrame) -> dict:
    """Monthly for all records; quarterly by cancer type, whose monthly counts are too small to show."""
    monthly = pd.crosstab(df["Cohort"], df["Month_Order"]).reindex(index=list(config.COHORTS), columns=range(1, 13), fill_value=0)
    monthly = privacy.suppress_counts(monthly)
    out = {
        "months": list(config.WINDOW_MONTHS), "quarters": list(config.WINDOW_QUARTERS),
        "monthly": {ALL: {key: [_count(v) for v in monthly.loc[cohort]] for cohort, key in KEYS.items()}},
        "quarterly": {},
    }
    parts = {kind: _quarter_counts(metrics.population(df, kind)) for kind in config.CANCER_TYPES}
    for kind, counts in parts.items():
        shown = privacy.suppress_counts(counts)
        out["quarterly"][kind] = {key: [_count(v) for v in shown.loc[cohort]] for cohort, key in KEYS.items()}
    out["quarterly"][ALL] = {
        key: [_count(v) for v in privacy.suppress_total(pd.DataFrame([parts[kind].loc[cohort] for kind in config.CANCER_TYPES]))]
        for cohort, key in KEYS.items()
    }
    return out


def control_chart(df: pd.DataFrame) -> dict | None:
    counts = spc.monthly_counts(df)
    if not spc.can_show(counts):
        return None
    limits = spc.c_chart(counts.iloc[: spc.BASELINE])
    found = spc.signals(counts, limits)
    return {
        "labels": [str(label) for label in counts.index], "counts": [int(v) for v in counts], "baseline": spc.BASELINE,
        "centre": _number(limits.centre), "upper": _number(limits.upper), "lower": _number(limits.lower),
        "flagged": sorted(spc.flagged(found)), "signals": [spc.describe(s, counts) for s in found],
    }


def survival(df: pd.DataFrame, population: str) -> dict:
    """Kaplan-Meier survival at whole months, stopped when fewer than `charts.MIN_AT_RISK` remain.

    The curve for all records also stops before the number at risk for one cancer type falls
    to a small count, which could otherwise be read by subtracting the other type.
    """
    out = {}
    for cohort, key in KEYS.items():
        sub = df[df["Cohort"] == cohort]
        frame = metrics.population(sub, population)
        time, event = frame["Survival_Months"].to_numpy(float), frame["Death_Flag"].to_numpy(bool)
        points = []
        for month in range(0, 34):
            at_risk = int((time >= month).sum())
            parts = [int((metrics.population(sub, kind)["Survival_Months"] >= month).sum()) for kind in config.CANCER_TYPES]
            if at_risk < charts.MIN_AT_RISK or (population == ALL and any(0 < n < config.SMALL_CELL for n in parts)):
                break
            alive = 100.0 if month == 0 else stats.survival_at(time, event, month)["value"] * 100
            points.append({"month": month, "alive": _number(alive), "atRisk": at_risk})
        out[key] = points
    return out


def _evidence(table: pd.DataFrame, checks: tuple[tuple[str, str, float], ...]) -> dict:
    """Whether the intervals behind a finding exclude "no change", and whether a test survives correction."""
    excludes, survives = [], False
    for metric_id, population, null in checks:
        row = metrics.get(table, metric_id, population, metrics.CHANGE)
        if not pd.isna(row["ci_low"]):
            excludes.append(bool(row["ci_low"] > null or row["ci_high"] < null))
        survives = survives or bool(row["p_holm"] < 0.05)
    interval = "unknown" if not excludes else "excludes" if all(excludes) else "includes" if not any(excludes) else "mixed"
    return {"interval": interval, "survives": survives}


# One entry per sentence of `report.findings`, in the same order: title, section, population and the rows behind it.
FINDING_LINKS = (
    ("HCC referrals", "overview", HCC, (("M01", HCC, 1.0),)),
    ("ICC referrals", "overview", ICC, (("M01", ICC, 1.0),)),
    ("Symptomatic presentation", "diagnosis", HCC, (("M02", HCC, 0.0),)),
    ("Found by surveillance", "diagnosis", HCC, (("M03", HCC, 0.0),)),
    ("Found incidentally", "diagnosis", HCC, (("M04", HCC, 0.0),)),
    ("Tumour size", "diagnosis", HCC, (("M07", HCC, 0.0), ("M06", HCC, 0.0))),
    ("ICC stage IV", "diagnosis", ICC, (("M08", ICC, 0.0),)),
    ("Wait to treatment", "treatment", HCC, (("M14", HCC, 0.0),)),
    ("HCC survival", "treatment", HCC, (("M17", HCC, 0.0), ("M21", HCC, 1.0))),
    ("ICC survival", "treatment", ICC, (("M17", ICC, 0.0), ("M21", ICC, 1.0))),
)


def findings(table: pd.DataFrame) -> list[dict]:
    out = []
    for sentence, (title, section, population, checks) in zip(report.findings(table), FINDING_LINKS, strict=True):
        text = sentence.split(":**", 1)[1].strip()
        text = text[0].upper() + text[1:]
        out.append({"title": title, "text": text, "section": section, "population": population, **_evidence(table, checks)})
    return out


def payload(df: pd.DataFrame) -> dict:
    table = privacy.suppress_metrics(metrics.compute(df))
    derived = _derived(df)
    charts_by_population = {}
    for population in config.POPULATIONS:
        charts_by_population[population] = {
            v.key: breakdown(derived, v, population) for v in VARIABLES if population == ALL or v.only in ("", population)
        }
    return {
        "meta": {
            "records": int(len(df)), "smallCell": config.SMALL_CELL, "census": f"{config.CENSUS_DATE:%d %B %Y}",
            "populations": list(config.POPULATIONS), "tests": int(table["p_value"].notna().sum()),
        },
        "variables": [
            {"key": v.key, "title": v.title, "section": v.section, "metrics": list(v.metric_ids), "only": v.only, "note": v.note}
            for v in VARIABLES
        ],
        "breakdowns": charts_by_population,
        "metrics": metric_rows(table),
        "time": referrals_over_time(df),
        "control": control_chart(df),
        "survival": {population: survival(df, population) for population in config.POPULATIONS},
        "findings": findings(table),
    }
