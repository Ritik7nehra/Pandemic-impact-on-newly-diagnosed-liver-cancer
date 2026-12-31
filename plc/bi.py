"""Files for the BI tools and the cloud build.

    python -m plc.bi            # write bi/data, the Tableau table and the made-up cloud seeds
    python -m plc.bi --package  # also rebuild the Tableau workbook (needs requirements-tableau.txt)
    python -m plc.bi --check    # fail if the committed files are out of date

The study figures come only from reports/bi, which holds aggregates with small counts hidden.
This module never reads the study file. The claim records it writes are fabricated.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from claims_sim import PERIOD_END, PERIOD_START, codes
from claims_sim.generate import generate
from claims_sim.measure import BENEFICIARIES, SEED, run
from plc import config, metrics, tableau

SOURCE = config.ROOT / "reports" / "bi"
BI = config.ROOT / "bi"
TABLEAU_TABLE = BI / "tableau" / "metrics.csv"
TABLEAU_WORKBOOK = BI / "tableau" / "liver_outcomes.twbx"
SEEDS = config.ROOT / "build" / "bq_seeds"  # not committed

POPULATION_NAMES = {
    "All PLC": "All primary liver cancer",
    "HCC": "Hepatocellular carcinoma",
    "ICC": "Intrahepatic cholangiocarcinoma",
}


def star() -> dict[str, pd.DataFrame]:
    """A star schema: one fact per cohort value, one per change between cohorts, three dimensions."""
    facts = pd.read_csv(SOURCE / "fact_metric.csv").rename(columns={"suppressed": "hidden"})
    cohort_rows = facts[facts["cohort"] != metrics.CHANGE]
    change_rows = facts[facts["cohort"] == metrics.CHANGE]
    dim_metric = pd.read_csv(SOURCE / "dim_metric.csv").rename(columns={"name": "metric_name", "primary": "is_primary"})
    cohorts = pd.read_csv(SOURCE / "dim_cohort.csv")
    cohorts = cohorts[cohorts["cohort"] != metrics.CHANGE]
    return {
        "fact_value": cohort_rows[["metric_id", "population", "cohort", "value", "ci_low", "ci_high", "numerator", "denominator", "hidden"]],
        "fact_change": change_rows[["metric_id", "population", "value", "ci_low", "ci_high", "p_value", "p_holm", "hidden"]],
        "dim_metric": dim_metric,
        "dim_population": pd.DataFrame(
            [{"population": p, "population_name": POPULATION_NAMES[p], "sort_order": i} for i, p in enumerate(config.POPULATIONS, start=1)]
        ),
        "dim_cohort": cohorts.assign(sort_order=[config.COHORTS.index(c) + 1 for c in cohorts["cohort"]]),
    }


def shown(value: float, unit: str, hidden: bool) -> str:
    """The text a table cell displays."""
    if hidden:
        return "Hidden (small count)"
    if pd.isna(value):
        return "Not defined"
    if unit == "count":
        return f"{value:,.0f}"
    if unit == "%":
        return f"{value:.1f}%"
    if unit in ("mm", "years"):
        return f"{value:.0f} {unit}"
    if unit == "months":
        return f"{value:.1f} months"
    return f"{value:.3f}"


def flat(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One wide table for Tableau: every cohort value with its labels."""
    names = tables["dim_metric"][["metric_id", "metric_name", "unit"]]
    out = tables["fact_value"].merge(names, on="metric_id", validate="many_to_one", sort=False)
    out = out.merge(tables["dim_cohort"][["cohort", "sort_order"]], on="cohort", validate="many_to_one", sort=False)
    out["metric"] = out["metric_id"] + " " + out["metric_name"]
    out["shown"] = [shown(v, u, h) for v, u, h in zip(out["value"], out["unit"], out["hidden"], strict=True)]
    out["hidden"] = out["hidden"].map({True: "Yes", False: "No"})
    columns = ["metric_id", "metric", "unit", "population", "cohort", "sort_order", "value", "ci_low", "ci_high",
               "numerator", "denominator", "hidden", "shown"]
    return out[columns].rename(columns={"sort_order": "cohort_order"}).sort_values(["metric_id", "population", "cohort_order"], kind="stable")


def documents() -> dict[Path, str]:
    """Every committed file this module generates."""
    tables = star()
    text = {BI / "data" / f"{name}.csv": frame.to_csv(index=False, lineterminator="\n") for name, frame in tables.items()}
    text[TABLEAU_TABLE] = flat(tables).to_csv(index=False, lineterminator="\n")
    return text


def simulation_tables(adjudicated: pd.DataFrame, beneficiaries: pd.DataFrame, expected: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """The made-up records the cloud measure runs on, with the answers Python gets from them."""
    flags = ["met_without_imaging_claim", "imaging_contradicts_code"]
    expected = expected.assign(**{flag: expected[flag].astype(bool).map({True: "true", False: "false"}) for flag in flags})
    count = expected["status"].value_counts()
    met, exceptions, not_met = (int(count.get(name, 0)) for name in ("met", "exception", "not_met"))
    summary = {
        "eligible": len(expected), "met": met, "exceptions": exceptions, "not_met": not_met,
        "not_reported": int(count.get("not_reported", 0)),
        **{flag: int((expected[flag] == "true").sum()) for flag in flags},
        "data_completeness_pct": 100.0 * (met + exceptions + not_met) / len(expected) if len(expected) else None,
        "performance_pct": 100.0 * met / (met + not_met) if met + not_met else None,
    }
    return {
        "sim_beneficiary": beneficiaries,
        "sim_claim": adjudicated,
        "sim_value_set": pd.DataFrame([(n, c) for n, values in codes.VALUE_SETS.items() for c in values], columns=["name", "code"]),
        "sim_measurement_period": pd.DataFrame({"start_dt": [PERIOD_START.isoformat()], "end_dt": [PERIOD_END.isoformat()]}),
        "sim_expected_patient": expected,
        "sim_expected_summary": pd.DataFrame([summary]),
    }


def write_seeds(folder: Path, tables: dict[str, pd.DataFrame] | None = None) -> None:
    if tables is None:
        extract = generate(BENEFICIARIES, SEED)
        result = run(extract)
        tables = simulation_tables(result.claims, extract.beneficiary, result.patients)
    folder.mkdir(parents=True, exist_ok=True)
    for name, frame in tables.items():
        frame.to_csv(folder / f"{name}.csv", index=False, lineterminator="\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m plc.bi", description="Files for the BI tools and the cloud build.")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--check", action="store_true")
    action.add_argument("--package", action="store_true")
    args = parser.parse_args(argv)
    wide = flat(star())

    if args.check:
        files = documents()
        stale = [path.relative_to(config.ROOT).as_posix() for path, text in files.items()
                 if not path.exists() or path.read_text(encoding="utf-8") != text]
        if tableau.stale(TABLEAU_WORKBOOK, wide, files[TABLEAU_TABLE]):
            stale.append(f"{TABLEAU_WORKBOOK.relative_to(config.ROOT).as_posix()} (rebuild with --package)")
        if stale:
            print(f"Out of date: {', '.join(stale)}. Run `python -m plc.bi`.")
            return 1
        print("BI files are up to date.")
        return 0
    for path, text in documents().items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    write_seeds(SEEDS)
    if args.package:
        tableau.package(TABLEAU_WORKBOOK, wide, TABLEAU_TABLE.read_text(encoding="utf-8"))
    print(f"BI files written to {BI.relative_to(config.ROOT)}/ and made-up claim seeds to {SEEDS.relative_to(config.ROOT)}/.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
