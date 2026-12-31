"""Two logistic regression models, their internal validation, and the statistics report.

    python -m plc.models          # write reports/statistics.md
    python -m plc.models --check  # fail if the committed report is out of date

The models describe this one audit. They are validated by bootstrap on the same data
only, show associations rather than causes, and are not for clinical use.
"""
from __future__ import annotations

import argparse
import math
import re
import sys
import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

from plc import config, crosscheck, power
from plc.stats import Z95, survival_at

PATH = config.ROOT / "reports" / "statistics.md"
BOOTSTRAPS = 500
INTERCEPT = "(Intercept)"


@dataclass(frozen=True)
class Model:
    key: str
    title: str
    outcome: str
    x: pd.DataFrame  # one column per parameter, named as R names it
    y: np.ndarray
    excluded: int  # records left out for a missing value


def _base(frame: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        {
            INTERCEPT: 1.0,
            "pandemic": (frame["Cohort"] == config.PAN).astype(float),
            "age10": frame["Age"].astype(float) / 10,
            "male": (frame["Gender"] == "M").astype(float),
        },
        index=frame.index,
    )


def symptomatic_model(df: pd.DataFrame) -> Model:
    frame = df.dropna(subset=["Age", "Gender", "Mode_Presentation"])
    frame = frame[frame["Cancer_Type_Simple"].isin(config.CANCER_TYPES)]
    x = _base(frame)
    x["hcc"] = (frame["Cancer_Type_Simple"] == "HCC").astype(float)
    y = (frame["Mode_Presentation"] == "Symptomatic").to_numpy(float)
    return Model("symptomatic", "Symptomatic presentation, all patients", "presented with symptoms", x, y, len(df) - len(frame))


def death_model(df: pd.DataFrame) -> Model:
    """Death within 9 months in HCC. Records censored before 9 months have no known outcome and are left out."""
    hcc = df[df["Cancer_Type_Simple"] == "HCC"]
    frame = hcc.dropna(subset=["Age", "Gender", "Mode_Presentation", "HCC_BCLC_Stage", "Survival_Months"])
    frame = frame[~((frame["Death_Flag"] == 0) & (frame["Survival_Months"] < 9))]
    x = _base(frame)
    # Reference group: BCLC 0, A and B pooled (not advanced). 0 and A alone have too few deaths to compare against.
    stage = frame["HCC_BCLC_Stage"].astype(str)
    for level in ("C", "D"):
        x[f"bclc{level}"] = (stage == level).astype(float)
    for level in ("Surveillance", "Symptomatic"):
        x[f"route{level}"] = (frame["Mode_Presentation"] == level).astype(float)
    y = ((frame["Death_Flag"] == 1) & (frame["Survival_Months"] <= 9)).to_numpy(float)
    return Model("death_9m_hcc", "Death within 9 months, HCC", "died within 9 months", x, y, len(hcc) - len(frame))


def fit(x, y, offset=None):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # separation is checked by the caller
        return sm.GLM(y, x, family=sm.families.Binomial(), offset=offset).fit(tol=1e-12, maxiter=100)


def _usable(result) -> bool:
    return bool(result.converged and np.all(np.abs(np.asarray(result.params)) < 20))


def c_statistic(y: np.ndarray, p: np.ndarray) -> float:
    """Chance that a random case is given a higher risk than a random non-case."""
    cases = int(y.sum())
    others = len(y) - cases
    if not cases or not others:
        return float("nan")
    return float((stats.rankdata(p)[y == 1].sum() - cases * (cases + 1) / 2) / (cases * others))


def performance(y: np.ndarray, linear: np.ndarray) -> dict:
    """Discrimination and calibration of a linear predictor against outcomes."""
    p = 1 / (1 + np.exp(-linear))
    slope = fit(np.column_stack([np.ones_like(linear), linear]), y).params[1]
    in_the_large = fit(np.ones((len(y), 1)), y, offset=linear).params[0]
    return {"c": c_statistic(y, p), "slope": float(slope), "in_the_large": float(in_the_large), "brier": float(np.mean((p - y) ** 2))}


def validate(model: Model, repeats: int = BOOTSTRAPS, seed: int = config.SEED) -> dict:
    """Harrell's bootstrap: subtract from the apparent performance the average optimism of refitted models."""
    x, y = model.x.to_numpy(float), model.y
    apparent = performance(y, x @ np.asarray(fit(x, y).params))
    rng = np.random.default_rng(seed)
    optimism, skipped = [], 0
    for _ in range(repeats):
        rows = rng.integers(0, len(y), len(y))
        refit = fit(x[rows], y[rows]) if 0 < y[rows].sum() < len(rows) else None
        if refit is None or not _usable(refit):
            skipped += 1
            continue
        coefficients = np.asarray(refit.params)
        own = performance(y[rows], x[rows] @ coefficients)
        original = performance(y, x @ coefficients)
        optimism.append({k: own[k] - original[k] for k in own})
    corrected = {k: apparent[k] - float(np.mean([o[k] for o in optimism])) for k in apparent}
    return {"apparent": apparent, "corrected": corrected, "used": len(optimism), "skipped": skipped}


def fifths(model: Model) -> pd.DataFrame:
    """Predicted against observed risk in five equal groups. Counts from 1 to 4 are hidden."""
    p = np.asarray(fit(model.x.to_numpy(float), model.y).predict(model.x.to_numpy(float)))
    group = pd.qcut(stats.rankdata(p, method="ordinal"), 5, labels=False)
    table = pd.DataFrame({"group": group, "p": p, "y": model.y}).groupby("group").agg(n=("y", "size"), predicted=("p", "mean"), events=("y", "sum"))
    low = config.SMALL_CELL
    small = ((table["events"] > 0) & (table["events"] < low)) | ((table["n"] - table["events"] > 0) & (table["n"] - table["events"] < low))
    if small.sum() == 1:  # a single hidden cell could be recovered from the total, so hide a second
        small[table.loc[~small, "events"].idxmin()] = True
    table["hidden"] = small
    return table.reset_index(drop=True)


# Report ----------------------------------------------------------------------


def _two(value: float) -> str:
    return f"{round(value, 2) + 0.0:.2f}"  # adding 0.0 turns -0.00 into 0.00


def _p(value: float) -> str:
    return "<0.001" if value < 0.001 else f"{value:.3f}"


def _table(head: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    lines += ["| " + " | ".join(str(v) for v in row) + " |" for row in rows]
    return "\n".join(lines) + "\n"


TERMS = {
    "pandemic": "Pandemic year (vs the year before)",
    "age10": "Age, per 10 years",
    "male": "Male",
    "hcc": "HCC (vs ICC)",
    "bclcC": "BCLC C (vs 0, A or B)",
    "bclcD": "BCLC D (vs 0, A or B)",
    "routeSurveillance": "Found by surveillance (vs incidental)",
    "routeSymptomatic": "Presented with symptoms (vs incidental)",
}


def _model_section(model: Model, note: str = "") -> str:
    result = fit(model.x, model.y)
    rows = [
        [TERMS[name], f"{math.exp(b):.2f}", f"{math.exp(b - Z95 * se):.2f} to {math.exp(b + Z95 * se):.2f}", _p(p)]
        for name, b, se, p in zip(model.x.columns, result.params, result.bse, result.pvalues, strict=True)
        if name != INTERCEPT
    ]
    check = validate(model)
    measures = (("c-statistic (0.5 is chance, 1 is perfect)", "c"), ("Calibration slope (1 is ideal)", "slope"),
                ("Calibration in the large (0 is ideal)", "in_the_large"), ("Brier score (lower is better)", "brier"))
    validation = [[label, _two(check["apparent"][key]), _two(check["corrected"][key])] for label, key in measures]
    groups = [
        [i + 1, int(r.n), f"{r.predicted * 100:.0f}%", "Hidden" if r.hidden else f"{int(r.events)} ({r.events / r.n * 100:.0f}%)"]
        for i, r in enumerate(fifths(model).itertuples())
    ]
    parameters = len(model.x.columns) - 1
    events = int(model.y.sum())
    skipped = f" {check['skipped']} resamples could not be fitted and were left out." if check["skipped"] else ""
    return (
        f"### {model.title}\n\n"
        f"Outcome: {model.outcome}. {len(model.y)} patients, {events} events, {parameters} parameters "
        f"({min(events, len(model.y) - events) / parameters:.0f} of the rarer outcome per parameter). Left out for missing values: {model.excluded}.\n\n"
        + (f"{note}\n\n" if note else "")
        + _table(["Term", "Odds ratio", "95% interval", "p"], rows)
        + f"\nBootstrap validation ({check['used']} resamples).{skipped}\n\n"
        + _table(["Measure", "Apparent", "Corrected for optimism"], validation)
        + "\nPredicted and observed risk, in fifths from lowest to highest predicted risk (same data as the fit):\n\n"
        + _table(["Fifth", "Patients", "Mean predicted", "Observed events"], groups)
    )


DEATH_NOTE = (
    "Stages 0, A and B are pooled as the reference. B was first kept separate, but the 0 and A group had fewer than 5 deaths and many "
    "bootstrap resamples could not be fitted, so the grouping was changed after seeing that.\n\n"
    "Read the period term with care: stage and presentation route may themselves have changed with the period, so this is not the overall "
    "pandemic effect (the 9-month survival comparison, M17, is closer to that). Surveillance finds tumours earlier, so its lower odds may "
    "partly reflect lead time."
)


def _hazards_section(r: pd.DataFrame) -> str:
    ph = r[r["section"] == "ph"]
    rows, smallest_global, smallest_term = [], [], []
    for (population, model), cells in ph.groupby(["population", "group"], sort=False):
        values = dict(zip(cells["statistic"], cells["value"], strict=True))
        terms = {k[:-2]: v for k, v in values.items() if k.endswith("_p") and k != "GLOBAL_p"}
        smallest_global.append(values["GLOBAL_p"])
        smallest_term.append(min(terms.values()))
        label = "M21, all follow-up" if model == "M21" else "M22, first 9 months"
        rows.append([population, label, f"{values['GLOBAL_chisq']:.2f}", int(values["GLOBAL_df"]), _p(values["GLOBAL_p"]), _p(terms["pandemic"]), _p(min(terms.values()))])
    if min(smallest_global + smallest_term) >= 0.05:
        verdict = (
            f"No test gave p below 0.05 (smallest overall p {_p(min(smallest_global))}, smallest single-term p {_p(min(smallest_term))}). "
            "That is no evidence against proportional hazards, not proof of them: with groups this small a real departure could be missed."
        )
    else:
        verdict = (
            f"At least one test gave p below 0.05 (smallest overall p {_p(min(smallest_global))}, smallest single-term p {_p(min(smallest_term))}). "
            "Where hazards are not proportional, read a hazard ratio as an average over follow-up and use the fixed-horizon and restricted-mean figures."
        )
    return _table(["Population", "Cox model", "Chi-square", "df", "Overall p", "p for the period term", "Smallest single-term p"], rows) + "\n" + verdict + "\n"


def _agreement_section(df: pd.DataFrame, r: pd.DataFrame) -> str:
    result = crosscheck.compare(r, crosscheck.python_values(df))
    labels = {"km": "Kaplan-Meier", "logrank": "Log-rank", "cox": "Cox regression", "logistic": "Logistic regression"}
    rows = [[labels[section], len(cells), int((~cells["ok"]).sum()), crosscheck.TOLERANCE_TEXT[section]] for section, cells in result.groupby("section", sort=False)]
    return _table(["Results", "Values compared", "Outside tolerance", "Tolerance"], rows)


def _design_section(df: pd.DataFrame) -> str:
    rows = []
    for population in config.POPULATIONS:
        frame = df if population == "All PLC" else df[df["Cancer_Type_Simple"] == population]
        parts = [frame[frame["Cohort"] == c] for c in config.COHORTS]
        n1, n2 = len(parts[0]), len(parts[1])
        baselines = (
            ("Symptomatic presentation", float((parts[0]["Mode_Presentation"] == "Symptomatic").mean())),
            ("Alive at 9 months", survival_at(parts[0]["Survival_Months"], parts[0]["Death_Flag"], 9)["value"]),
        )
        for label, p1 in baselines:
            up, down = (power.detectable_difference(p1, n1, n2, sign) for sign in (1, -1))
            rows.append([population, label, f"{n1} and {n2}", f"{p1 * 100:.0f}%", f"+{up * 100:.0f} points", f"-{down * 100:.0f} points"])
    ratios = []
    for population in config.POPULATIONS:
        frame = df if population == "All PLC" else df[df["Cancer_Type_Simple"] == population]
        n1, n2 = (int((frame["Cohort"] == c).sum()) for c in config.COHORTS)
        for label, deaths in (("All follow-up", frame["Death_Flag"] == 1), ("First 9 months", (frame["Death_Flag"] == 1) & (frame["Survival_Months"] <= 9))):
            ratio = power.detectable_hazard_ratio(int(deaths.sum()), n1, n2)
            ratios.append([population, label, int(deaths.sum()), f"{ratio:.2f} or more", f"{1 / ratio:.2f} or less"])
    return (
        f"Smallest true change detectable with {power.POWER:.0%} power at a two-sided {power.ALPHA:.0%} level, from the group sizes and the "
        "pre-pandemic rate. These are design calculations, not power worked out from the observed differences, and they ignore multiple testing.\n\n"
        + _table(["Population", "Measure", "Patients before and during", "Before", "Rise detectable", "Fall detectable"], rows)
        + "\nHazard ratios (Schoenfeld's formula):\n\n"
        + _table(["Population", "Follow-up", "Deaths", "Above 1", "Below 1"], ratios)
    )


def _trial_section() -> str:
    control, treatment = power.TRIAL_CONTROL, power.TRIAL_TREATMENT
    needed = power.sample_size_two_proportions(control, treatment)
    randomised = power.inflate_for_dropout(needed, power.TRIAL_DROPOUT)
    one = power.simulate_trial(randomised, control, treatment, power.TRIAL_DROPOUT)
    rows = [
        ["Randomised", one["assigned"][0], one["assigned"][1]],
        ["With an outcome", one["analysed"][0], one["analysed"][1]],
        ["On-time surveillance", *[f"{k} ({k / n:.1%})" for k, n in zip(one["on_time"], one["analysed"], strict=True)]],
    ]
    sensitivity = [
        [f"{c:.0%}", *[power.sample_size_two_proportions(c, c + d) for d in (0.10, 0.15)]] for c in (0.50, 0.60, 0.70, 0.80)
    ]
    return (
        "**SIMULATED DATA. No patient was randomised and no reminder was sent.** The protocol is in "
        "[docs/experiment_protocol.md](../docs/experiment_protocol.md).\n\n"
        f"Assumed on-time surveillance: {control:.0%} with usual care, {treatment:.0%} with reminders. "
        f"That needs {needed} patients per arm with an outcome, or {randomised} randomised allowing for {power.TRIAL_DROPOUT:.0%} dropout.\n\n"
        "One simulated trial, analysed as the protocol sets out:\n\n"
        + _table(["", "Usual care", "Reminders"], rows)
        + f"\nDifference {one['difference'] * 100:.1f} points (95% interval {one['low'] * 100:.1f} to {one['high'] * 100:.1f}), p {_p(one['p'])}. "
        f"Sample ratio check p {_p(one['ratio_check_p'])}.\n\n"
        f"Over 20000 simulated trials of {needed} per arm: the test found the difference in {power.rejection_rate(needed, control, treatment):.1%} "
        f"(target {power.POWER:.0%}), and reported one in {power.rejection_rate(needed, control, control):.1%} when the arms were truly equal "
        f"(target {power.ALPHA:.0%}).\n\n"
        "Patients per arm needed under other assumptions:\n\n"
        + _table(["On time with usual care", "To detect +10 points", "To detect +15 points"], sensitivity)
    )


def report(df: pd.DataFrame, r: pd.DataFrame) -> str:
    return (
        "# Statistical checks, models and study design\n\n"
        "Written by `python -m plc.models`. Exploratory analysis of one published audit: associations, not causes. "
        "The models are validated on the same data only and are **not for clinical use**. p-values here are not adjusted for multiple testing.\n\n"
        "## 1. Cross-check in R\n\n"
        "[r/crosscheck.R](../r/crosscheck.R) reads the source file itself and recomputes the results with R 4.6.2 and its survival package. "
        "Its output is [r_crosscheck.csv](r_crosscheck.csv).\n\n"
        + _agreement_section(df, r)
        + "\n## 2. Proportional hazards (tested in R only, `cox.zph`)\n\n"
        + _hazards_section(r)
        + "\n## 3. Logistic regression\n\n"
        "No values are imputed. Predictors were chosen on clinical grounds, not by testing them. Performance status is not in the "
        "death model because BCLC stage already uses it.\n\n"
        + _model_section(symptomatic_model(df))
        + "\n"
        + _model_section(death_model(df), DEATH_NOTE)
        + "\n## 4. What these group sizes could detect\n\n"
        + _design_section(df)
        + "\n## 5. A hypothetical surveillance reminder trial\n\n"
        + _trial_section()
    )


NUMBER = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?")


def same_report(a: str, b: str, tolerance: float = 0.011) -> bool:
    """Equal text, with numbers allowed to differ by floating-point noise between machines."""
    if NUMBER.sub("#", a) != NUMBER.sub("#", b):
        return False
    return all(abs(float(x) - float(y)) <= tolerance for x, y in zip(NUMBER.findall(a), NUMBER.findall(b), strict=True))


def main(argv: list[str] | None = None) -> int:
    from plc import transform

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    text = report(transform.load_analysis_frame(), crosscheck.read(crosscheck.COMMITTED))
    if not args.check:
        PATH.write_text(text, encoding="utf-8")
        print(f"Wrote {PATH.name}")
        return 0
    current = PATH.exists() and same_report(text, PATH.read_text(encoding="utf-8"))
    print("Statistics report is up to date." if current else "Run `python -m plc.models` and commit the result.")
    return 0 if current else 1


if __name__ == "__main__":
    sys.exit(main())
