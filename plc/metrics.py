"""Metric catalogue and computation.

Each metric has a stable ID. Reports, the dashboard, SQL, lineage and the narrative
feature all cite these IDs, so a number can always be traced to one definition.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from plc import config, stats

CHANGE = "Change"
ALL, HCC, ICC = config.POPULATIONS
EVERY = config.POPULATIONS


@dataclass(frozen=True)
class Metric:
    metric_id: str
    name: str
    definition: str
    unit: str
    populations: tuple[str, ...]
    source_fields: tuple[str, ...]
    shown_in: str  # dashboard tab
    change_type: str  # what the "Change" row holds
    method: str
    primary: bool = False


def _m(*args, **kwargs) -> Metric:
    return Metric(*args, **kwargs)


CATALOGUE: tuple[Metric, ...] = (
    _m("M01", "Referrals", "Records with a new diagnosis referred in the window.", "count", EVERY, ("Year", "Cancer"), "Overview", "rate ratio", "Exact conditional Poisson", True),
    _m("M02", "Symptomatic presentation", "Symptomatic / all records.", "%", EVERY, ("Mode_Presentation",), "Pandemic impact", "difference (points)", "Wilson; Newcombe"),
    _m("M03", "Surveillance presentation", "Found by surveillance / all records.", "%", EVERY, ("Mode_Presentation",), "Pandemic impact", "difference (points)", "Wilson; Newcombe"),
    _m("M04", "Incidental presentation", "Incidental / all records.", "%", EVERY, ("Mode_Presentation",), "Pandemic impact", "difference (points)", "Wilson; Newcombe"),
    _m("M05", "Presentation route distribution", "Three presentation routes by cohort.", "Cramer's V", EVERY, ("Mode_Presentation",), "Pandemic impact", "association", "Chi-square", True),
    _m("M06", "Median tumour size", "Median diameter where recorded.", "mm", EVERY, ("Size",), "Pandemic impact", "difference of medians", "Bootstrap; Mann-Whitney", True),
    _m("M07", "Mean tumour size", "Mean diameter where recorded.", "mm", EVERY, ("Size",), "Pandemic impact", "difference of means", "Welch t-test"),
    _m("M08", "Advanced stage", "HCC: BCLC C or D. ICC: TNM IV. Denominator: stage recorded.", "%", (HCC, ICC), ("HCC_BCLC_Stage", "ICC_TNM_Stage"), "Pandemic impact", "difference (points)", "Wilson; Newcombe"),
    _m("M09", "TNM stage distribution", "TNM stage by cohort.", "Cramer's V", (HCC, ICC), ("HCC_TNM_Stage", "ICC_TNM_Stage"), "Pandemic impact", "association", "Chi-square"),
    _m("M10", "BCLC stage distribution", "BCLC stage by cohort.", "Cramer's V", (HCC,), ("HCC_BCLC_Stage",), "Pandemic impact", "association", "Chi-square"),
    _m("M11", "Spontaneous haemorrhage", "Haemorrhage / records with the flag recorded.", "%", (HCC,), ("Bleed",), "Pandemic impact", "difference (points)", "Wilson; Newcombe; Fisher exact"),
    _m("M12", "Curative-intent first treatment", "OLTx, resection or ablation / treatment recorded.", "%", EVERY, ("Treatment_grps",), "Treatment and survival", "difference (points)", "Wilson; Newcombe"),
    _m("M13", "Supportive care only", "Supportive care / treatment recorded.", "%", EVERY, ("Treatment_grps",), "Treatment and survival", "difference (points)", "Wilson; Newcombe"),
    _m("M14", "Median wait to first treatment", "Months from MDT to treatment; active treatment with a non-negative time.", "months", EVERY, ("Time_MDM_1st_treatment", "Treatment_grps"), "Treatment and survival", "difference of medians", "Bootstrap; Mann-Whitney"),
    _m("M15", "Consistent surveillance", "Consistent / programme patients with adherence recorded.", "%", (HCC,), ("Surveillance_programme", "Surveillance_effectiveness"), "Surveillance", "difference (points)", "Wilson; Newcombe"),
    _m("M16", "6-month survival", "Alive 6 months after MDT discussion.", "%", EVERY, ("Survival_fromMDM", "Alive_Dead"), "Treatment and survival", "difference (points)", "Exact proportion or Kaplan-Meier"),
    _m("M17", "9-month survival", "Alive 9 months after MDT discussion. 9 months is the longest horizon every living patient reached.", "%", EVERY, ("Survival_fromMDM", "Alive_Dead"), "Treatment and survival", "difference (points)", "Exact proportion or Kaplan-Meier"),
    _m("M18", "Median survival", "Kaplan-Meier median from MDT discussion.", "months", EVERY, ("Survival_fromMDM", "Alive_Dead"), "Treatment and survival", "difference of medians", "Kaplan-Meier"),
    _m("M19", "Mean survival within 9 months", "Restricted mean survival time to 9 months.", "months", EVERY, ("Survival_fromMDM", "Alive_Dead"), "Treatment and survival", "difference of means", "Kaplan-Meier area; Greenwood"),
    _m("M20", "Survival curves compared", "Log-rank test over all follow-up.", "p-value", EVERY, ("Survival_fromMDM", "Alive_Dead"), "Treatment and survival", "test only", "Log-rank"),
    _m("M21", "Adjusted hazard ratio", "Pandemic vs pre-pandemic, adjusted for age and gender (stratified by type for All PLC).", "hazard ratio", EVERY, ("Survival_fromMDM", "Alive_Dead", "Age", "Gender", "Cancer"), "Treatment and survival", "hazard ratio", "Cox regression"),
    _m("M22", "Adjusted hazard ratio, 9-month follow-up", "As M21 with everyone censored at 9 months, so follow-up is equal.", "hazard ratio", EVERY, ("Survival_fromMDM", "Alive_Dead", "Age", "Gender", "Cancer"), "Treatment and survival", "hazard ratio", "Cox regression"),
    _m("M23", "Median age", "Median age in years.", "years", EVERY, ("Age",), "Clinical profile", "difference of medians", "Bootstrap; Mann-Whitney"),
    _m("M24", "Performance status 0-1", "PS 0 or 1 / PS recorded.", "%", EVERY, ("PS",), "Clinical profile", "difference (points)", "Wilson; Newcombe"),
    _m("M25", "Male", "Male / all records.", "%", EVERY, ("Gender",), "Clinical profile", "difference (points)", "Wilson; Newcombe"),
    _m("M26", "Cirrhosis", "Cirrhosis / records with the flag recorded.", "%", (HCC,), ("Cirrhosis",), "Clinical profile", "difference (points)", "Wilson; Newcombe"),
)

BY_ID = {m.metric_id: m for m in CATALOGUE}

COLUMNS = ["metric_id", "population", "cohort", "value", "ci_low", "ci_high", "numerator", "denominator", "p_value", "p_holm", "suppressed"]


def _row(metric_id, population, cohort, value=np.nan, low=np.nan, high=np.nan, k=np.nan, n=np.nan, p=np.nan) -> dict:
    return {
        "metric_id": metric_id, "population": population, "cohort": cohort, "value": value,
        "ci_low": low, "ci_high": high, "numerator": np.nan if k is None else k,
        "denominator": n, "p_value": p, "p_holm": np.nan, "suppressed": False,
    }


def population(df: pd.DataFrame, name: str) -> pd.DataFrame:
    return df if name == ALL else df[df["Cancer_Type_Simple"] == name]


def _proportion(rows, mid, pop, parts, eligible, hit, exact_test=False):
    counts = []
    for cohort, sub in parts.items():
        base = sub[eligible(sub)]
        k, n = int(hit(base).sum()), len(base)
        p, low, high = stats.wilson(k, n)
        rows.append(_row(mid, pop, cohort, p * 100, low * 100, high * 100, k, n))
        counts.append((k, n))
    (k1, n1), (k2, n2) = counts
    diff, low, high = stats.newcombe_diff(k1, n1, k2, n2)
    p_value = np.nan
    if exact_test and n1 and n2:
        p_value = stats.fisher_p(k1, n1, k2, n2)
    rows.append(_row(mid, pop, CHANGE, diff * 100, low * 100, high * 100, p=p_value))


def _continuous(rows, mid, pop, parts, values, statistic):
    arrays = []
    for cohort, sub in parts.items():
        data = values(sub).dropna().to_numpy(float)
        centre = float(statistic(data)) if len(data) else np.nan
        rows.append(_row(mid, pop, cohort, centre, n=len(data)))
        arrays.append(data)
    if statistic is np.mean:
        diff, low, high, p = stats.mean_difference(*arrays)
    else:
        diff, low, high = stats.median_difference(*arrays)
        p, _ = stats.mann_whitney(*arrays)
    rows.append(_row(mid, pop, CHANGE, diff, low, high, p=p))


def _distribution(rows, mid, pop, frame, column):
    table = pd.crosstab(frame["Cohort"], frame[column]).reindex(list(config.COHORTS), fill_value=0)
    p, v, _ = stats.chi_square(table.to_numpy())
    rows.append(_row(mid, pop, CHANGE, v, p=p))


def _survival(rows, pop, frame, parts):
    arrays = {c: (s["Survival_Months"].to_numpy(float), s["Death_Flag"].to_numpy(bool)) for c, s in parts.items()}
    for mid, horizon in (("M16", 6), ("M17", 9)):
        results = []
        for cohort, (time, event) in arrays.items():
            r = stats.survival_at(time, event, horizon)
            rows.append(_row(mid, pop, cohort, r["value"] * 100, r["low"] * 100, r["high"] * 100, r["k"], r["n"]))
            results.append(r)
        before, after = results
        if before["exact"] and after["exact"]:
            diff, low, high = stats.newcombe_diff(before["k"], before["n"], after["k"], after["n"])
        else:
            diff, low, high = stats.difference_from_se(before["value"], before["se"], after["value"], after["se"])
        rows.append(_row(mid, pop, CHANGE, diff * 100, low * 100, high * 100))

    medians, restricted = [], []
    for cohort, (time, event) in arrays.items():
        median, low, high = stats.km_median(time, event)
        rows.append(_row("M18", pop, cohort, median, low, high, n=len(time)))
        medians.append(median)
        mean, se = stats.rmst(time, event, 9)
        rows.append(_row("M19", pop, cohort, mean, mean - stats.Z95 * se, mean + stats.Z95 * se, n=len(time)))
        restricted.append((mean, se))
    rows.append(_row("M18", pop, CHANGE, medians[1] - medians[0]))
    diff, low, high = stats.difference_from_se(*restricted[0], *restricted[1])
    rows.append(_row("M19", pop, CHANGE, diff, low, high))

    group = frame["Cohort"].to_numpy()
    p = stats.log_rank(frame["Survival_Months"].to_numpy(float), frame["Death_Flag"].to_numpy(int), group)
    rows.append(_row("M20", pop, CHANGE, p, p=p))
    for mid, truncate in (("M21", None), ("M22", 9.0)):
        ratio, low, high, p = stats.cox_hazard_ratio(frame, stratify_by_type=pop == ALL, truncate=truncate)
        rows.append(_row(mid, pop, CHANGE, ratio, low, high, p=p))


def compute(df: pd.DataFrame) -> pd.DataFrame:
    """All metrics, long format, unsuppressed. Pass through `privacy.suppress_metrics` before output."""
    rows: list[dict] = []
    everyone = lambda s: pd.Series(True, index=s.index)  # noqa: E731
    recorded = lambda column: (lambda s: s[column].notna())  # noqa: E731
    equals = lambda column, *values: (lambda s: s[column].isin(values))  # noqa: E731

    for pop in config.POPULATIONS:
        frame = population(df, pop)
        parts = {c: frame[frame["Cohort"] == c] for c in config.COHORTS}

        for cohort, sub in parts.items():
            rows.append(_row("M01", pop, cohort, len(sub), k=len(sub)))
        ratio, low, high, p = stats.rate_ratio(len(parts[config.PRE]), len(parts[config.PAN]))
        rows.append(_row("M01", pop, CHANGE, ratio, low, high, p=p))

        for mid, route in (("M02", "Symptomatic"), ("M03", "Surveillance"), ("M04", "Incidental")):
            _proportion(rows, mid, pop, parts, everyone, equals("Mode_Presentation", route))
        _distribution(rows, "M05", pop, frame, "Mode_Presentation")
        _continuous(rows, "M06", pop, parts, lambda s: s["Size"], np.median)
        _continuous(rows, "M07", pop, parts, lambda s: s["Size"], np.mean)

        if pop != ALL:
            column, advanced = ("HCC_BCLC_Stage", ("C", "D")) if pop == HCC else ("ICC_TNM_Stage", ("IV",))
            _proportion(rows, "M08", pop, parts, recorded(column), equals(column, *advanced))
            _distribution(rows, "M09", pop, frame, f"{pop}_TNM_Stage")
        if pop == HCC:
            _distribution(rows, "M10", pop, frame, "HCC_BCLC_Stage")
            _proportion(rows, "M11", pop, parts, recorded("Bleed"), equals("Bleed", "Y"), exact_test=True)
            _proportion(
                rows, "M15", pop, parts,
                lambda s: s["Surveillance_programme"].eq("Y").fillna(False) & s["Surveillance_effectiveness"].notna(),
                equals("Surveillance_effectiveness", "Consistent"),
            )
            _proportion(rows, "M26", pop, parts, recorded("Cirrhosis"), equals("Cirrhosis", "Y"))

        _proportion(rows, "M12", pop, parts, recorded("Treatment_grps"), equals("Treatment_Category", "Curative intent"))
        _proportion(rows, "M13", pop, parts, recorded("Treatment_grps"), equals("Treatment_Category", "Supportive care"))
        _continuous(
            rows, "M14", pop, parts,
            lambda s: s.loc[s["Treatment_grps"].notna() & s["Treatment_grps"].ne("Supportive care") & s["Time_MDM_1st_treatment"].ge(0), "Time_MDM_1st_treatment"],
            np.median,
        )
        _survival(rows, pop, frame, parts)
        _continuous(rows, "M23", pop, parts, lambda s: s["Age"], np.median)
        _proportion(rows, "M24", pop, parts, recorded("PS"), lambda s: s["PS"].le(1))
        _proportion(rows, "M25", pop, parts, everyone, equals("Gender", "M"))

    out = pd.DataFrame(rows, columns=COLUMNS)
    out["p_holm"] = stats.holm(out["p_value"].astype(float).tolist())
    return out.sort_values(["metric_id", "population"], kind="stable").reset_index(drop=True)


def get(table: pd.DataFrame, metric_id: str, pop: str, cohort: str) -> pd.Series:
    match = table[(table["metric_id"] == metric_id) & (table["population"] == pop) & (table["cohort"] == cohort)]
    if len(match) != 1:
        raise KeyError(f"{metric_id} / {pop} / {cohort}: {len(match)} rows")
    return match.iloc[0]
