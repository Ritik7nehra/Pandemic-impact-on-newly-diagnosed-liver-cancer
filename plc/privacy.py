"""Small-cell suppression for anything shown or exported.

This reduces casual disclosure. It is not a formal disclosure-control method: a
determined reader could still difference overlapping populations or filters.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from plc import config
from plc.metrics import CHANGE

# Metrics whose categories partition a population, so one hidden cell can be subtracted back.
EXCLUSIVE_GROUPS = (("M02", "M03", "M04"),)
VALUE_COLUMNS = ["value", "ci_low", "ci_high", "numerator", "p_value", "p_holm"]


def _is_small(numerator: float, denominator: float, threshold: int) -> bool:
    if 0 < denominator < threshold:
        return True
    if np.isnan(numerator):
        return False
    if 0 < numerator < threshold:
        return True
    return not np.isnan(denominator) and 0 < denominator - numerator < threshold


def suppress_metrics(table: pd.DataFrame, threshold: int = config.SMALL_CELL) -> pd.DataFrame:
    out = table.copy()
    cohort_rows = out["cohort"] != CHANGE
    out["suppressed"] = [
        bool(is_cohort) and _is_small(float(k), float(n), threshold)
        for is_cohort, k, n in zip(cohort_rows, out["numerator"], out["denominator"], strict=True)
    ]

    for group in EXCLUSIVE_GROUPS:
        members = out[cohort_rows & out["metric_id"].isin(group)]
        for _, cells in members.groupby(["population", "cohort"]):
            if cells["suppressed"].sum() == 1:
                visible = cells[~cells["suppressed"] & (cells["numerator"] > 0)]
                if len(visible):
                    out.loc[visible["numerator"].idxmin(), "suppressed"] = True

    # A change row would let a hidden cohort value be worked out from the other one.
    hidden = out.loc[out["suppressed"], ["metric_id", "population"]].drop_duplicates()
    keys = set(map(tuple, hidden.to_numpy()))
    out.loc[[(m, p) in keys and c == CHANGE for m, p, c in zip(out["metric_id"], out["population"], out["cohort"], strict=True)], "suppressed"] = True

    out.loc[out["suppressed"], VALUE_COLUMNS] = np.nan
    out.loc[out["suppressed"] & (out["denominator"] < threshold), "denominator"] = np.nan
    return out


def suppress_counts(counts: pd.DataFrame, threshold: int = config.SMALL_CELL) -> pd.DataFrame:
    """Mask small cells in a table with one row per group and one column per category.

    The next smallest cell is hidden as well while a row has a single hidden cell, or while its
    hidden cells add up to a small count, because their total can be read from the other cells.
    """
    out = counts.astype(float)
    for index, row in out.iterrows():
        small = (row > 0) & (row < threshold)
        while small.any() and (small.sum() == 1 or row[small].sum() < threshold):
            others = row[(row > 0) & ~small]
            if others.empty:
                break
            small[others.idxmin()] = True
        out.loc[index, small] = np.nan
    return out


def distribution(df: pd.DataFrame, column: str, groups: tuple[str, ...] = config.COHORTS) -> pd.DataFrame:
    """Suppressed long table of counts and shares of `column` by cohort."""
    values = df[column].astype("string").fillna("Not recorded")
    counts = pd.crosstab(df["Cohort"], values).reindex([g for g in groups if g in set(df["Cohort"])], fill_value=0)
    totals = counts.sum(axis=1)
    shown = suppress_counts(counts)
    rows = []
    for cohort in shown.index:
        for level in shown.columns:
            n = shown.loc[cohort, level]
            if not np.isnan(n) and n > 0:
                rows.append((cohort, level, int(n), n / totals[cohort] * 100))
        hidden_total = totals[cohort] - np.nansum(shown.loc[cohort].to_numpy())
        if hidden_total >= config.SMALL_CELL:
            rows.append((cohort, "Suppressed (small counts)", np.nan, hidden_total / totals[cohort] * 100))
    return pd.DataFrame(rows, columns=["Cohort", "Category", "Cases", "Percent"])
