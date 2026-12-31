"""The BI files and the cloud build must show the same figures as the reports, and nothing else.

The dbt tests are skipped unless dbt is installed (requirements-dbt.txt); the CI dbt job sets
PLC_REQUIRE_DBT=1 so they cannot skip there. The extract test needs requirements-tableau.txt.
"""
import io
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from claims_sim.generate import Builder
from claims_sim.measure import run
from claims_sim.scenarios import SCENARIOS
from plc import bi, config, tableau

DBT = Path(sys.executable).with_name("dbt")
CLOUD = bi.BI / "bigquery"
KEYS = ["metric_id", "population", "cohort"]


def data(name: str) -> pd.DataFrame:
    return pd.read_csv(bi.BI / "data" / f"{name}.csv")


def test_committed_bi_files_are_up_to_date():
    assert bi.main(["--check"]) == 0


def test_the_two_facts_hold_every_reported_value_once():
    reported = pd.read_csv(bi.SOURCE / "fact_metric.csv")
    both = pd.concat([data("fact_value"), data("fact_change").assign(cohort="Change")])
    assert len(both) == len(reported) and not both.duplicated(KEYS).any()
    joined = reported.merge(both, on=KEYS, suffixes=("", "_bi"), validate="one_to_one")
    assert len(joined) == len(reported)
    np.testing.assert_allclose(joined["value"], joined["value_bi"], equal_nan=True)
    assert (joined["suppressed"] == joined["hidden"]).all()


@pytest.mark.parametrize("path", ["data/fact_value.csv", "tableau/metrics.csv"])
def test_no_small_count_is_exported(path):
    table = pd.read_csv(bi.BI / path)
    hidden = table["hidden"].isin([True, "Yes"])
    assert table.loc[hidden, ["value", "ci_low", "ci_high", "numerator"]].isna().all().all()
    for counts in (table["numerator"], table["denominator"] - table["numerator"]):
        assert not counts.between(1, config.SMALL_CELL - 1).any()


def test_workbook_holds_only_the_aggregate_table():
    with zipfile.ZipFile(bi.TABLEAU_WORKBOOK) as archive:
        assert sorted(archive.namelist()) == ["Data/metrics.csv", "Data/metrics.hyper", "liver_outcomes.twb"]
        xml = archive.read("liver_outcomes.twb").decode()
        table = pd.read_csv(io.BytesIO(archive.read("Data/metrics.csv")))
    pd.testing.assert_frame_equal(table, pd.read_csv(bi.TABLEAU_TABLE))
    assert "/Users/" not in xml and "C:\\" not in xml
    root = ET.fromstring(xml)
    assert {c.get("directory") for c in root.iter("connection") if c.get("class") == "textscan"} == {"Data"}
    assert {c.get("dbname") for c in root.iter("connection") if c.get("class") == "hyper"} == {"Data/metrics.hyper"}
    assert [sheet.get("name") for sheet in root.iter("worksheet")] == [sheet["name"] for sheet in tableau.SHEETS]
    wanted = {metric for sheet in tableau.SHEETS for metric in sheet["metrics"]}
    assert wanted <= set(table["metric_id"])


def test_extract_matches_the_table(tmp_path):
    api = pytest.importorskip("tableauhyperapi")
    with zipfile.ZipFile(bi.TABLEAU_WORKBOOK) as archive:
        path = Path(archive.extract("Data/metrics.hyper", tmp_path))
    with api.HyperProcess(api.Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU, parameters={"log_dir": str(tmp_path)}) as hyper:
        with api.Connection(hyper.endpoint, str(path)) as connection:
            rows = connection.execute_list_query('SELECT "metric_id", "population", "cohort", "value" FROM "Extract"."Extract"')
    stored = pd.DataFrame(rows, columns=[*KEYS, "value"]).astype({"value": float}).sort_values(KEYS, ignore_index=True)
    expected = pd.read_csv(bi.TABLEAU_TABLE)[[*KEYS, "value"]].sort_values(KEYS, ignore_index=True)
    pd.testing.assert_frame_equal(stored, expected, check_dtype=False)


def test_dax_refers_to_real_columns_measures_and_metrics():
    dax = (bi.BI / "powerbi" / "measures.dax").read_text(encoding="utf-8")
    tables = {name: set(frame.columns) for name, frame in bi.star().items()}
    references = re.findall(r"\b(\w+)\[(\w+)\]", dax)
    assert references and all(column in tables.get(table, set()) for table, column in references)
    measures = set(re.findall(r"^(\S.*?) =\s*$", dax, flags=re.MULTILINE))
    assert set(re.findall(r"(?<![\w\]])\[([^\]]+)\]", dax)) <= measures
    assert set(re.findall(r'"(M\d\d)"', dax)) <= set(data("dim_metric")["metric_id"])


def test_power_bi_readme_figures_match_the_data():
    text = (bi.BI / "powerbi" / "README.md").read_text(encoding="utf-8")
    values = data("fact_value").set_index(KEYS)["value"]
    rows = re.findall(r"^\| (M\d\d) \| (All PLC) \| ([\d.]+)%? \| ([\d.]+)%? \|$", text, flags=re.MULTILINE)
    assert len(rows) == 3
    for metric, population, before, during in rows:
        assert float(before) == pytest.approx(values[metric, population, config.PRE], abs=0.05)
        assert float(during) == pytest.approx(values[metric, population, config.PAN], abs=0.05)


def test_cloud_project_cannot_reach_study_rows():
    files = [p for p in CLOUD.rglob("*") if p.suffix in (".sql", ".yml")]
    text = "\n".join(p.read_text(encoding="utf-8") for p in files)
    assert files and "covid" not in text.lower()
    assert 'seed-paths: ["../data", ' in text
    per_person = {"Age", "Gender", "Survival_fromMDM", "age_years", "survival_months"}
    for path in (bi.BI / "data").glob("*.csv"):
        assert not per_person & set(pd.read_csv(path, nrows=0).columns), path.name


def build(seeds: Path, work: Path) -> subprocess.CompletedProcess:
    env = os.environ | {
        "PLC_BI_SEEDS": str(seeds),
        "PLC_BI_DATABASE": str(work / "plc_bi.duckdb"),
        "DO_NOT_TRACK": "1",
        "DBT_SEND_ANONYMOUS_USAGE_STATS": "false",
        "DBT_VERSION_CHECK": "false",
    }
    command = [str(DBT), "--no-use-colors", "build", "--project-dir", str(CLOUD), "--profiles-dir", str(CLOUD), "--target", "local",
               "--target-path", str(work / "target"), "--log-path", str(work / "logs")]
    return subprocess.run(command, cwd=CLOUD, env=env, capture_output=True, text=True, check=False)


def scenario_tables() -> dict[str, pd.DataFrame]:
    """Every named test patient in one extract, with IDs made unique."""
    claims, beneficiaries, expected = [], [], []
    for scenario in SCENARIOS:
        builder = Builder()
        bene = scenario.build(builder)
        extract = builder.extract()
        result = run(extract)
        mine = result.patients[result.patients["BENE_ID"] == bene]
        assert (mine["status"].iloc[0] if len(mine) else None) == scenario.expected.status, scenario.id
        prefix = f"{scenario.id}-"
        claims.append(result.claims.assign(CLM_ID=prefix + result.claims["CLM_ID"], BENE_ID=prefix + result.claims["BENE_ID"]))
        beneficiaries.append(extract.beneficiary.assign(BENE_ID=prefix + extract.beneficiary["BENE_ID"]))
        expected.append(result.patients.assign(BENE_ID=prefix + result.patients["BENE_ID"]))
    return bi.simulation_tables(pd.concat(claims), pd.concat(beneficiaries), pd.concat(expected))


@pytest.mark.parametrize("seeds", ["generated", "scenarios"])
def test_cloud_models_give_the_python_results(seeds, tmp_path):
    if not DBT.exists():
        if os.environ.get("PLC_REQUIRE_DBT") == "1":
            raise RuntimeError("PLC_REQUIRE_DBT is set but dbt is not installed")
        pytest.skip("dbt is not installed; see requirements-dbt.txt")
    folder = tmp_path / "seeds"
    bi.write_seeds(folder, None if seeds == "generated" else scenario_tables())
    done = build(folder, tmp_path)
    assert done.returncode == 0, done.stdout[-4000:]
    assert "patients_match_python" in done.stdout and "summary_matches_python" in done.stdout
