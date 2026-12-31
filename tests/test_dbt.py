"""The dbt models must give the same rows, check counts and metric values as the Python package.

Skipped unless dbt is installed (requirements-dbt.txt). The CI dbt job sets PLC_REQUIRE_DBT=1, so it
cannot skip there. Failure messages name columns and metric keys only, never record values.
"""
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from plc import config, metrics, quality, schema, source, synthetic, transform

DBT = Path(sys.executable).with_name("dbt")
PROJECT = config.ROOT / "dbt"

if not DBT.exists():
    if os.environ.get("PLC_REQUIRE_DBT") == "1":
        raise RuntimeError("PLC_REQUIRE_DBT is set but dbt is not installed")
    pytest.skip("dbt is not installed; see requirements-dbt.txt", allow_module_level=True)

import duckdb  # noqa: E402  (installed with dbt)

SQL_METRICS = {"M01", "M02", "M03", "M04", "M06", "M07", "M08", "M11", "M12", "M13", "M14", "M15", "M16", "M17", "M18", "M19", "M23", "M24", "M25", "M26"}
KEYS = ["metric_id", "population", "cohort"]


def build(data: Path, work: Path) -> subprocess.CompletedProcess:
    env = os.environ | {
        "PLC_SOURCE_FILE": str(data),
        "PLC_CODEBOOK": str(source.CODEBOOK_PATH),
        "PLC_DBT_DATABASE": str(work / "plc.duckdb"),
        "DO_NOT_TRACK": "1",
        "DBT_SEND_ANONYMOUS_USAGE_STATS": "false",
        "DBT_VERSION_CHECK": "false",
    }
    command = [str(DBT), "--no-use-colors", "build", "--project-dir", str(PROJECT), "--profiles-dir", str(PROJECT),
               "--target-path", str(work / "target"), "--log-path", str(work / "logs")]
    return subprocess.run(command, cwd=PROJECT, env=env, capture_output=True, text=True, check=False)


def edge_cases(path: Path) -> Path:
    """Synthetic records altered to reach the paths the study data may not."""
    data = synthetic.generate(rows=400, seed=11)
    alive = data.index[data["Alive_Dead"] == "Alive"]
    dead = data.index[data["Alive_Dead"] == "Dead"]
    supportive = data.index[data["Treatment_grps"] == "Supportive care"]
    icc = data.index[data["Cancer"] == "N"]
    not_incidental = data.index[data["Mode_Presentation"] != "Incidental"]
    no_programme = data.index[(data["Cancer"] == "Y") & (data["Surveillance_programme"] == "N")]

    data.loc[alive[::4], "Survival_fromMDM"] = 2.5  # censored before 6 and 9 months, so Kaplan-Meier is used
    data.loc[dead[:6], "Survival_fromMDM"] = 6.0  # deaths exactly on a horizon
    data.loc[dead[6:12], "Survival_fromMDM"] = 9.0
    data.loc[dead[12], "Survival_fromMDM"] = -1.0
    data.loc[icc[:3], "Prev_known_cirrhosis"] = "Y"
    data.loc[icc[3], "HCC_TNM_Stage"] = "I"
    data.loc[not_incidental[0], "Type_of_incidental_finding"] = "Primary care\u2014routine"
    data.loc[no_programme[0], "Surveillance_effectiveness"] = "Consistent"
    data.loc[supportive[0], "Time_MDM_1st_treatment"] = 1.0
    data.loc[0, "Size"] = 500
    data.loc[1, "Gender"] = " M "
    data.loc[2:4, "Treatment_grps"] = "NA"
    data.loc[5:7, "PS"] = None
    pd.concat([data, data.iloc[[20]]]).to_csv(path, index=False, lineterminator="\n", encoding="utf-8")
    return path


@pytest.fixture(scope="module", params=["study", "edge"])
def built(request, tmp_path_factory):
    work = tmp_path_factory.mktemp(request.param)
    data = config.RAW_PATH if request.param == "study" else edge_cases(work / "edge.csv")
    done = build(data, work)
    assert done.returncode == 0, done.stdout[-4000:]
    raw = transform.read_csv_with_fallback(data)
    connection = duckdb.connect(str(work / "plc.duckdb"), read_only=True)
    yield {"name": request.param, "work": work, "raw": raw, "clean": transform.prepare_dataframe(raw), "db": connection}
    connection.close()
    (work / "plc.duckdb").unlink()  # record-level, so it does not stay in the temp folder


def _different(left: pd.Series, right: pd.Series, numeric: bool) -> int:
    if numeric:
        a, b = left.astype(float).to_numpy(), right.astype(float).to_numpy()
        return int((~np.isclose(a, b, rtol=0, atol=1e-9, equal_nan=True)).sum())
    a, b = left.astype("string"), right.astype("string")
    return int((~((a == b).fillna(False) | (a.isna() & b.isna()))).sum())


def test_derived_rows_match_python(built):
    result = built["db"].sql("select * from int_referrals order by record_number").df()
    expected = built["clean"].reset_index(drop=True)
    assert len(result) == len(expected)
    fields = schema.RAW_FIELDS + schema.DERIVED_FIELDS
    assert {f.name for f in fields} <= set(result.columns)
    differences = {f.name: _different(result[f.name], expected[f.name], f.kind != "category") for f in fields}
    assert {name: count for name, count in differences.items() if count} == {}


def test_check_counts_match_python(built):
    python = {c.check_id: c.affected for c in quality.run_checks(built["raw"]) + quality.reconcile(built["raw"], built["clean"])}
    dbt = Counter()
    for result in json.loads((built["work"] / "target" / "run_results.json").read_text(encoding="utf-8"))["results"]:
        match = re.match(r"(dq|rc)\d\d(?=_)", result["unique_id"].split(".")[2])
        if result["unique_id"].startswith("test.") and match:
            dbt[match.group().upper()] += result["failures"] or 0
    assert {key: dbt[key] for key in python} == python
    if built["name"] == "edge":  # the comparison only means something if the checks find things
        assert all(python[f"DQ{number:02d}"] > 0 for number in (6, 7, 8, 9, 10, 11, 12, 13))


def test_metrics_match_python(built):
    python = metrics.compute(built["clean"])
    python = python[python["metric_id"].isin(SQL_METRICS) & (python["cohort"] != metrics.CHANGE)].set_index(KEYS).sort_index()
    dbt = built["db"].sql("select * from mart_metrics").df().set_index(KEYS).sort_index()
    assert list(dbt.index) == list(python.index)
    for column in ("value", "numerator", "denominator"):
        a, b = dbt[column].astype(float).to_numpy(), python[column].astype(float).to_numpy()
        different = ~np.isclose(a, b, rtol=0, atol=1e-9, equal_nan=True)
        assert [key for key, wrong in zip(dbt.index, different, strict=True) if wrong] == [], column
    if built["name"] == "edge":  # censored before 9 months, so no exact numerator
        assert python.loc["M17", "numerator"].isna().all()


def test_columns_and_cohorts_match_the_python_contract(built):
    columns = {row[0]: row[1] for row in built["db"].sql("describe stg_referrals").fetchall()}
    assert set(columns) == {"record_number", *(f.name for f in schema.RAW_FIELDS)}
    assert {name for name, kind in columns.items() if kind == "DOUBLE"} == {f.name for f in schema.RAW_FIELDS if f.kind != "category"}
    cohorts = built["db"].sql("select cohort, window_start, window_end from dim_cohort order by cohort_key").fetchall()
    assert cohorts == [(name, start, end) for name, (start, end) in config.COHORT_WINDOWS.items()]


def test_codebook_covers_exactly_the_allowed_values():
    book = source.read_codebook()
    for field in schema.RAW_FIELDS:
        if field.kind == "category":
            labels = {label.replace("\u2014", "-") for label in book[field.name].values()}
            aliases = {"Pre-pandemic"} if field.name == "Year" else set()
            assert labels | aliases == set(field.allowed), field.name


def test_a_failed_error_check_stops_the_build(tmp_path):
    data = synthetic.generate(rows=60, seed=5)
    data.loc[0, "Gender"] = "X"
    data.to_csv(tmp_path / "bad.csv", index=False, lineterminator="\n")
    done = build(tmp_path / "bad.csv", tmp_path)
    assert done.returncode != 0
    results = json.loads((tmp_path / "target" / "run_results.json").read_text(encoding="utf-8"))["results"]
    failed = [r["unique_id"].split(".")[2] for r in results if r["status"] == "fail"]
    assert failed == ["dq03_gender_in_codebook"]
    assert next(r for r in results if r["unique_id"] == "model.plc.mart_metrics")["status"] == "skipped"
    (tmp_path / "plc.duckdb").unlink()


def test_lineage_diagram_matches_the_project(built):
    nodes = json.loads((built["work"] / "target" / "manifest.json").read_text(encoding="utf-8"))["nodes"]
    models = {key: node for key, node in nodes.items() if node["resource_type"] == "model"}
    names = {node["name"] for node in models.values()}
    edges = {(models[parent]["name"], node["name"]) for node in models.values() for parent in node["depends_on"]["nodes"] if parent in models}
    diagram = (config.ROOT / "docs" / "data_model.md").read_text(encoding="utf-8")
    drawn = {(a, b) for a, b in re.findall(r"^\s*(\w+) --> (\w+)\s*$", diagram, re.MULTILINE) if a in names and b in names}
    assert drawn == edges
