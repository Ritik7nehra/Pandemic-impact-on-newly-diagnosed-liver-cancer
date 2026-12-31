"""Run the claim journey and the measure on fabricated records, and write the report."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from claims_sim import BANNER, PERIOD_END, PERIOD_START, SEED, codes, journey
from claims_sim.generate import Extract

HERE = Path(__file__).resolve().parent
SPECIFICATION = "https://qpp.cms.gov/docs/QPP_quality_measure_specifications/CQM-Measures/2026_Measure_401_MIPSCQM.pdf"
BENEFICIARIES = 800


@dataclass(frozen=True)
class Result:
    claims: pd.DataFrame  # every submitted claim with REJECT_CD
    ledger: pd.DataFrame
    reconciliation: dict
    patients: pd.DataFrame  # one row per eligible patient
    summary: dict


def database(extract: Extract, adjudicated: pd.DataFrame) -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    extract.beneficiary.to_sql("beneficiary", connection, index=False)
    adjudicated.to_sql("claim", connection, index=False)
    pd.DataFrame([(name, code) for name, values in codes.VALUE_SETS.items() for code in values], columns=["name", "code"]).to_sql(
        "value_set", connection, index=False
    )
    pd.DataFrame({"start_dt": [PERIOD_START.isoformat()], "end_dt": [PERIOD_END.isoformat()]}).to_sql("measurement_period", connection, index=False)
    connection.executescript((HERE / "measure.sql").read_text(encoding="utf-8"))
    return connection


def run(extract: Extract) -> Result:
    adjudicated = journey.adjudicate(extract)
    ledger = journey.post_to_ledger(adjudicated)
    connection = database(extract, adjudicated)
    patients = pd.read_sql_query("SELECT * FROM patient_status ORDER BY BENE_ID", connection)
    summary = pd.read_sql_query("SELECT * FROM measure_summary", connection).to_dict("records")[0]
    connection.close()
    for name in ("data_completeness_pct", "performance_pct"):
        if pd.isna(summary[name]):
            summary[name] = None
    return Result(adjudicated, ledger, journey.reconcile(adjudicated, ledger), patients, summary)


def _percent(value: float | None) -> str:
    return "not defined" if value is None else f"{value:.2f}%"


def _table(header: list[str], rows: list[list]) -> list[str]:
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]


def report(result: Result, beneficiaries: int = BENEFICIARIES, seed: int = SEED) -> str:
    s, r = result.summary, result.reconciliation
    rejected = result.claims["REJECT_CD"].value_counts().to_dict()
    lines = [
        "# Simulated measure report",
        "",
        f"**{BANNER}.** Every record is fabricated and every probability behind it is invented, so these figures say nothing about real care.",
        "",
        f"Measure: an independent implementation of [CMS MIPS Quality ID 401]({SPECIFICATION}) (2026), not certified or validated. "
        f"Measurement period {PERIOD_START.year}. {beneficiaries} fabricated beneficiaries, seed {seed}.",
        "",
        "## Claim journey",
        "",
        *_table(
            ["Step", "Stands in for the role of", "Claim lines rejected"],
            [[step, system, sum(rejected.get(code, 0) for code in reasons)] for step, system, reasons in journey.STEPS],
        ),
        "",
        *_table(["Code", "Reason", "Claim lines"], [[code, text, rejected.get(code, 0)] for code, text in journey.REASONS.items()]),
        "",
        "## Ledger reconciliation",
        "",
        "The ledger step stands in for the role of HIGLAS. Amounts are invented.",
        "",
        *_table(
            ["", "Claim lines", "Amount"],
            [[label, r[key], f"{r[key + '_cents'] / 100:,.2f}"] for label, key in (("Submitted", "submitted"), ("Posted", "posted"), ("Rejected", "rejected"))],
        ),
        "",
        f"Submitted equals posted plus rejected: **{'yes' if r['balanced'] else 'NO'}**.",
        "",
        "## Measure",
        "",
        *_table(["Eligible", "Met", "Exception", "Not met", "Not reported"], [[s["eligible"], s["met"], s["exceptions"], s["not_met"], s["not_reported"]]]),
        "",
        f"- Data completeness: **{_percent(s['data_completeness_pct'])}** (met, exception or not met, out of eligible)",
        f"- Performance rate: **{_percent(s['performance_pct'])}** (met, out of met plus not met)",
        "",
        "## Disagreements between reported codes and claims",
        "",
        f"- Reported as met with no imaging claim in the period: {s['met_without_imaging_claim']}",
        f"- Imaging claim present but reported as exception or not met: {s['imaging_contradicts_code']}",
        "",
        "Counts are not suppressed: no record here describes a person.",
        "",
    ]
    return "\n".join(lines)
