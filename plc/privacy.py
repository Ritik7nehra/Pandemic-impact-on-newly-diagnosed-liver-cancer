"""Small-cell suppression for anything shown or exported.

This reduces casual disclosure. It is not a formal disclosure-control method. The
total over both cancer types, and charts of fields a metric also reports, are
protected against subtraction, but a determined reader could still difference
overlapping filters.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from plc import config
from plc.metrics import ALL, CHANGE

# Metrics that count separate parts of one population, so a part can be subtracted from the rest.
EXCLUSIVE_GROUPS = (("M02", "M03", "M04"), ("M12", "M13"))
VALUE_COLUMNS = ["value", "ci_low", "ci_high", "numerator", "p_value", "p_holm"]
# Labels for missing values. How much is missing is published as data quality, so such a cell is no cover
# for another: a reader can take its count away from any total it was pooled into.
NOT_RECORDED = "Not recorded"
MISSING = (NOT_RECORDED, "Unknown")
# Categories that a metric reports on their own, by field. A chart of the field must not hide cells on
# both sides of one of these sets, or the published share gives back what the chart hides.
REPORTED_SETS: dict[str, tuple[tuple[str, ...], ...]] = {
    "Mode_Presentation": (("Symptomatic",), ("Surveillance",), ("Incidental",)),  # M02 to M04
    "HCC_BCLC_Stage": (("C", "D"),),  # M08
    "BCLC": (("C", "D"),),
    "ICC_TNM_Stage": (("IV",),),  # M08
    "Treatment_Category": (("Curative intent",), ("Supportive care",)),  # M12, M13
    "Surveillance_effectiveness": (("Consistent",),),  # M15
    "PS": (("0", "1"),),  # M24
    "Fitness": (("0", "1"),),
    "Gender": (("M",),),  # M25
    "Sex": (("Male",),),
    "Has_Cirrhosis": (("Cirrhosis",),),  # M26
}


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

    # Each rule can leave work for the other, so repeat until neither hides anything more.
    while True:
        before = int(out["suppressed"].sum())
        _protect_exclusive_groups(out, cohort_rows, threshold)
        _protect_cancer_totals(out, cohort_rows)
        if int(out["suppressed"].sum()) == before:
            break

    # A change row would let a hidden cohort value be worked out from the other one.
    hidden = out.loc[out["suppressed"], ["metric_id", "population"]].drop_duplicates()
    keys = set(map(tuple, hidden.to_numpy()))
    out.loc[[(m, p) in keys and c == CHANGE for m, p, c in zip(out["metric_id"], out["population"], out["cohort"], strict=True)], "suppressed"] = True

    out.loc[out["suppressed"], VALUE_COLUMNS] = np.nan
    out.loc[out["suppressed"] & (out["denominator"] < threshold), "denominator"] = np.nan
    return out


def _protect_exclusive_groups(out: pd.DataFrame, cohort_rows: pd.Series, threshold: int) -> None:
    for group in EXCLUSIVE_GROUPS:
        members = out[cohort_rows & out["metric_id"].isin(group)]
        for _, cells in members.groupby(["population", "cohort"]):
            hidden = cells[cells["suppressed"]]
            # Records counted by none of the metrics are one more unknown part.
            rest = cells["denominator"].max() - cells["numerator"].sum()
            rest = 0 if np.isnan(rest) else rest
            unknown = len(hidden) + (rest > 0)
            exposed = len(hidden) and (unknown == 1 or hidden["numerator"].sum() + rest < threshold)
            if exposed or (not len(hidden) and 0 < rest < threshold):
                visible = cells[~cells["suppressed"] & (cells["numerator"] > 0)]
                if len(visible):
                    out.loc[visible["numerator"].idxmin(), "suppressed"] = True


def _protect_cancer_totals(out: pd.DataFrame, cohort_rows: pd.Series) -> None:
    """A count over all records is HCC plus ICC: show it only when the count for each cancer type is shown."""
    counted = out[cohort_rows & out["numerator"].notna()]
    for _, cells in counted.groupby(["metric_id", "cohort"]):
        if set(cells["population"]) != set(config.POPULATIONS):
            continue
        total, parts = cells[cells["population"] == ALL], cells[cells["population"] != ALL]
        if parts["suppressed"].any():
            out.loc[total.index, "suppressed"] = True
        elif total["suppressed"].iloc[0]:  # hidden for another reason, so one type must be hidden too
            visible = parts[parts["numerator"] > 0]
            if len(visible):
                out.loc[visible["numerator"].idxmin(), "suppressed"] = True


def _blocks(rows: pd.DataFrame, splits: tuple, threshold: int) -> list[list]:
    """Groups of columns whose totals a reader can work out one by one from the published metrics.

    A split counts while every row's metric would be shown. If keeping to the groups would leave a
    small cell without cover, the smallest split is given up, as its metric is then hidden.
    """
    labels = list(rows.columns)
    total = rows.sum(axis=0)

    def published(split: list) -> bool:
        return all(not _is_small(float(row[split].sum()), float(row.sum()), threshold) for _, row in rows.iterrows())

    def uncovered(group: list) -> bool:
        cells = rows[[c for c in group if c not in MISSING]]
        if cells.columns.empty:
            return False
        has_small = ((cells > 0) & (cells < threshold)).any(axis=1)
        return bool((has_small & (((cells > 0).sum(axis=1) < 2) | (cells.sum(axis=1) < threshold))).any())

    in_force = [split for split in ([c for c in s if c in labels] for s in splits) if split and published(split)]
    while True:
        groups: dict[tuple, list] = {}
        for label in labels:
            key = (*(label in split for split in in_force), bool(in_force) and label in MISSING)
            groups.setdefault(key, []).append(label)
        if not in_force or not any(uncovered(group) for group in groups.values()):
            return list(groups.values())
        in_force.remove(min(in_force, key=lambda split: total[split].sum()))


def suppress_counts(counts: pd.DataFrame, threshold: int = config.SMALL_CELL, splits: tuple = ()) -> pd.DataFrame:
    """Mask small cells in a table with one row per group and one column per category.

    The next smallest cell is hidden as well while a row has a single hidden cell, or while its
    hidden cells add up to a small count, because their total can be read from the other cells.
    The same must hold with any missing-value cell left out, since a reader can find its count.
    `splits` are sets of columns whose totals are published elsewhere.
    """
    out = counts.astype(float)
    missing = pd.Series(counts.columns.isin(MISSING), index=counts.columns)
    for index, row in out.iterrows():
        small = (row > 0) & (row < threshold)
        for group in _blocks(counts.loc[[index]], splits, threshold):

            def thin(cells: pd.Series, values: pd.Series = row[group]) -> bool:
                return bool(cells.any() and (cells.sum() == 1 or values[cells].sum() < threshold))

            found = bool((small[group] & ~missing[group]).any())  # a small count that is not of missing values
            while thin(small[group]) or (found and thin(small[group] & ~missing[group])):
                spare = row[group][(row[group] > 0) & ~small[group]]
                if spare.empty:
                    break
                useful = spare[~missing[spare.index]]
                small[(useful if len(useful) else spare).idxmin()] = True
        out.loc[index, small] = np.nan
    return out


def suppress_total(parts: pd.DataFrame, threshold: int = config.SMALL_CELL, splits: tuple = ()) -> pd.Series:
    """Counts over all rows of `parts` together, hiding those that would give away a hidden part.

    A view of one row shows what `suppress_counts` leaves of it, so only the total can be changed
    here. It is hidden where exactly one row keeps the category from a reader, and further totals are
    hidden until the hidden ones cannot be worked out either.
    """
    withheld = suppress_counts(parts, threshold, splits).isna().to_numpy().copy()
    # A row's only hidden recorded value can be worked out once its missing count is known. Where that value is
    # cover rather than a small count, it is as good as shown.
    small = ((parts > 0) & (parts < threshold)).to_numpy()
    for position in range(len(parts)):
        for group in _blocks(parts.iloc[[position]], splits, threshold):
            recorded = parts.columns.isin([label for label in group if label not in MISSING])
            if (withheld[position] & recorded).sum() == 1:
                withheld[position, recorded & ~small[position]] = False
    hidden_rows = withheld.sum(axis=0)
    total = parts.sum(axis=0).to_numpy(float)
    hidden = ((total > 0) & (total < threshold)) | (hidden_rows == 1)
    missing = parts.columns.isin(MISSING)
    values = parts.to_numpy()
    found = ((values > 0) & (values < threshold)).any(axis=0) & ~missing
    for group in _blocks(parts, splits, threshold):
        inside = parts.columns.isin(group)
        while (hidden & inside).any():
            unknown = hidden & inside & (hidden_rows > 0)  # a total with no hidden row can be added up anyway
            # As in a row, the cover must still be enough with the missing-value totals left out.
            needed = [unknown] + ([unknown & ~missing] if (found & inside).any() else [])
            if all(cells.sum() >= 2 and total[cells].sum() >= threshold for cells in needed):
                break
            spare = np.flatnonzero(inside & (total > 0) & ~hidden)
            if not len(spare):
                break
            for better in (~missing & (hidden_rows > 0), ~missing, hidden_rows > 0):
                if better[spare].any():
                    spare = spare[better[spare]]
                    break
            hidden[spare[np.argmin(total[spare])]] = True
    return pd.Series(np.where(hidden, np.nan, total), index=parts.columns)


def _shown_counts(df: pd.DataFrame, values: pd.Series, counts: pd.DataFrame, column: str) -> pd.DataFrame:
    """`suppress_counts`, plus protection against subtracting one cancer type from a total over both."""
    splits = REPORTED_SETS.get(column, ())
    types = df.get("Cancer_Type_Simple")
    if column == "Cancer_Type_Simple" or types is None or types.nunique() < 2:
        return suppress_counts(counts, splits=splits)
    rows = {}
    for cohort in counts.index:
        here = df["Cohort"] == cohort
        parts = pd.crosstab(types[here], values[here]).reindex(columns=counts.columns, fill_value=0)
        rows[cohort] = suppress_total(parts, splits=splits)
    return pd.DataFrame(rows).T


def distribution(df: pd.DataFrame, column: str, groups: tuple[str, ...] = config.COHORTS) -> pd.DataFrame:
    """Suppressed long table of counts and shares of `column` by cohort."""
    values = df[column].astype("string").fillna(NOT_RECORDED)
    counts = pd.crosstab(df["Cohort"], values).reindex([g for g in groups if g in set(df["Cohort"])], fill_value=0)
    totals = counts.sum(axis=1)
    shown = _shown_counts(df, values, counts, column)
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
