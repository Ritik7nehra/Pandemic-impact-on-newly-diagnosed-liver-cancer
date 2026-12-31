"""The simulated claim journey and quality measure. All records here are fabricated."""
import ast
from pathlib import Path

import pandas as pd
import pytest

from claims_sim import BANNER, PERIOD_END, PERIOD_START, codes, journey, measure
from claims_sim.__main__ import main
from claims_sim.generate import Builder, generate
from claims_sim.scenarios import FLAGS, ON, SCENARIOS, actual

PACKAGE = Path(measure.__file__).resolve().parent


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: f"{s.id} {s.title}")
def test_scenario(scenario):
    assert actual(scenario) == scenario.expected


def test_every_rule_outcome_and_flag_has_a_scenario():
    expected = [s.expected for s in SCENARIOS]
    assert {code for o in expected for code in o.rejects} == set(journey.REASONS)
    assert {o.status for o in expected} == {"met", "exception", "not_met", "not_reported", None}
    assert {flag for o in expected for flag in o.flags} == set(FLAGS)
    assert {code for _, _, step_codes in journey.STEPS for code in step_codes} == set(journey.REASONS)


def test_specification_sample_calculation():
    """The worked example in the 2026 specification: 40 met, 10 exceptions, 20 not met, 10 not reported."""
    builder = Builder()
    for count, record in ((40, "imaging"), (10, codes.REPORTED_EXCEPTION), (20, codes.REPORTED_NOT_MET), (10, None)):
        for _ in range(count):
            bene = builder.eligible()
            if record == "imaging":
                builder.claim(bene, ON, codes.ULTRASOUND, dx=("K7460",))
            elif record:
                builder.report(bene, ON, record)
    summary = measure.run(builder.extract()).summary
    assert (summary["eligible"], summary["met"], summary["exceptions"], summary["not_met"], summary["not_reported"]) == (80, 40, 10, 20, 10)
    assert round(summary["data_completeness_pct"], 2) == 87.50
    assert round(summary["performance_pct"], 2) == 66.67


def test_no_eligible_patients_gives_no_rate():
    builder = Builder()
    builder.claim(builder.patient(), ON, dx=("I10",))
    result = measure.run(builder.extract())
    assert result.summary["eligible"] == 0
    assert result.summary["performance_pct"] is None and result.summary["data_completeness_pct"] is None
    assert "Performance rate: **not defined**" in measure.report(result)


def test_boundary_dates_are_accepted():
    builder = Builder()
    last_day = builder.provider("SIM-P901", end=ON)
    born_on_1_january = builder.patient(birth="2008-01-01", death=ON, partb_end=ON)
    builder.claim(born_on_1_january, PERIOD_START.isoformat(), dx=("B182", "K7460"))
    builder.claim(born_on_1_january, ON, codes.ULTRASOUND, dx=("K7460",), provider=last_day)
    new_years_eve = builder.eligible(PERIOD_END.isoformat())
    result = measure.run(builder.extract())
    assert result.claims["REJECT_CD"].isna().all()
    assert dict(zip(result.patients["BENE_ID"], result.patients["status"], strict=True)) == {born_on_1_january: "met", new_years_eve: "not_reported"}


def _reference_statuses(claims: pd.DataFrame, beneficiaries: pd.DataFrame) -> dict:
    """The measure again in plain Python, to compare with the SQL."""
    births = dict(zip(beneficiaries["BENE_ID"], beneficiaries["BENE_BIRTH_DT"], strict=True))
    inside = claims[claims["REJECT_CD"].isna() & claims["CLM_FROM_DT"].between(PERIOD_START.isoformat(), PERIOD_END.isoformat())]
    statuses = {}
    for bene, rows in inside.groupby("BENE_ID"):
        diagnoses = {code for field in journey.DIAGNOSIS_FIELDS for code in rows[field].dropna()}
        if not (diagnoses & set(codes.HCV) and diagnoses & set(codes.CIRRHOSIS)):
            continue
        born = pd.Timestamp(births[bene])
        visits = rows.loc[rows["SIM_SERVICE"] == codes.VISIT, "CLM_FROM_DT"]
        if not any(pd.Timestamp(day) >= born + pd.DateOffset(years=18) for day in visits):
            continue
        reported = set(rows["HCPCS_CD"].dropna())
        if set(rows["SIM_SERVICE"]) & set(codes.QUALIFYING_IMAGING) or codes.REPORTED_MET in reported:
            statuses[bene] = "met"
        elif codes.REPORTED_EXCEPTION in reported:
            statuses[bene] = "exception"
        else:
            statuses[bene] = "not_met" if codes.REPORTED_NOT_MET in reported else "not_reported"
    return statuses


@pytest.mark.parametrize("seed", [1, 2, 3, measure.SEED])
def test_sql_matches_a_python_version_of_the_measure(seed):
    extract = generate(600, seed)
    result = measure.run(extract)
    from_sql = dict(zip(result.patients["BENE_ID"], result.patients["status"], strict=True))
    assert len(from_sql) > 100
    assert from_sql == _reference_statuses(result.claims, extract.beneficiary)


def test_ledger_reconciles_and_notices_a_lost_or_altered_posting():
    result = measure.run(generate(200, 5))
    assert result.reconciliation["balanced"]
    assert not journey.reconcile(result.claims, result.ledger.iloc[1:])["balanced"]
    altered = result.ledger.assign(AMOUNT=result.ledger["AMOUNT"] + 0.01)
    assert not journey.reconcile(result.claims, altered)["balanced"]


def test_generated_records_are_repeatable_and_visibly_fabricated():
    first, second = generate(100, 9), generate(100, 9)
    for name in ("beneficiary", "provider", "claim"):
        pd.testing.assert_frame_equal(getattr(first, name), getattr(second, name))
    assert first.beneficiary["BENE_ID"].str.startswith("SIM-").all()
    assert first.claim["CLM_ID"].str.startswith("SIM-").all()
    assert first.provider["NPI"].str.startswith("SIM-").all()


def test_committed_documents_are_up_to_date(capsys):
    assert main(["--check"]) == 0, capsys.readouterr().out


def test_every_document_carries_the_banner():
    documents = sorted(PACKAGE.rglob("*.md"))
    assert len(documents) >= 6
    assert [p.name for p in documents if BANNER not in p.read_text(encoding="utf-8")] == []


def test_the_simulation_never_touches_the_study_data():
    for source in PACKAGE.glob("*.py"):
        tree = ast.parse(source.read_text(encoding="utf-8"))
        imported = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        imported += [alias.name for n in ast.walk(tree) if isinstance(n, ast.Import) for alias in n.names]
        assert [name for name in imported if name.split(".")[0] == "plc"] == [], source.name
        assert "covid" not in source.read_text(encoding="utf-8").lower(), source.name
