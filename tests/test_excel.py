"""The Excel workbook: aggregates and made-up records only, and in step with its script."""
import re
import zipfile
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook

from plc import config, excel, metrics, transform


@pytest.fixture(scope="module")
def book():
    return load_workbook(excel.PATH)


@pytest.fixture(scope="module")
def facts():
    return pd.read_csv(excel.BI / "fact_metric.csv")


@pytest.fixture(scope="module")
def dim():
    return pd.read_csv(excel.BI / "dim_metric.csv")


@pytest.fixture(scope="module")
def checks(facts, dim):
    return excel.checks(excel.made_up_records(), excel.study_rows(facts), dim)


def test_committed_workbook_matches_the_script():
    assert excel.is_current()


def test_a_changed_workbook_is_noticed(tmp_path):
    wb = load_workbook(excel.PATH)
    wb.save(tmp_path / "same.xlsx")
    assert excel.is_current(tmp_path / "same.xlsx")
    wb["Study_metrics"]["F4"] = -1
    wb.save(tmp_path / "changed.xlsx")
    assert not excel.is_current(tmp_path / "changed.xlsx")


def test_the_builder_never_reads_the_study_file(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("the study file was read")

    read, real = [], pd.read_csv

    def recording(path, *args, **kwargs):
        read.append(Path(path))
        return real(path, *args, **kwargs)

    monkeypatch.setattr(transform, "read_csv_with_fallback", refuse)
    monkeypatch.setattr(pd, "read_csv", recording)
    excel.build()
    assert read and {path.parent for path in read} == {excel.BI}


def test_records_are_labelled_and_fabricated(book):
    ws = book["Made_up_records"]
    assert ws["A1"].value == excel.BANNER
    ids = [ws.cell(row, 1).value for row in range(excel.FIRST, ws.max_row + 1)]
    assert len(ids) == excel.ROWS and all(value.startswith("SIM-") for value in ids)


def test_hidden_values_stay_hidden(book, facts, checks):
    hidden = facts[facts["suppressed"]]
    assert len(hidden)
    ws = book["Study_metrics"]
    rows = {(ws.cell(r, 2).value, ws.cell(r, 4).value): r for r in range(excel.FIRST, ws.max_row + 1)}
    columns = {config.PRE: 6, config.PAN: 9, metrics.CHANGE: 12}
    for record in hidden.itertuples():
        assert ws.cell(rows[(record.metric_id, record.population)], columns[record.cohort]).value == excel.HIDDEN
    checked = {(c["metric_id"], c["population"]) for c in checks if c["source"] != "Made-up records"}
    assert not checked & set(zip(hidden["metric_id"], hidden["population"], strict=True))


def test_every_reconciled_metric_has_a_row_per_population_and_cohort(checks):
    made_up = [c for c in checks if c["source"] == "Made-up records"]
    assert len(made_up) == len(excel.RECONCILED) * len(config.POPULATIONS) * len(config.COHORTS)
    assert all("Made_up_records!" in c["formula"] for c in made_up)


def test_study_changes_agree_within_their_tolerance(facts, dim, checks):
    """The same arithmetic the Excel formulas do, so a data change cannot leave a mismatch unnoticed."""
    rows = {(r["metric_id"], r["population"]): r for r in excel.study_rows(facts)}
    kinds = dict(zip(dim["metric_id"], dim["change_row_holds"], strict=True))
    study = [c for c in checks if c["source"] != "Made-up records"]
    assert len(study) > 40
    for check in study:
        row = rows[(check["metric_id"], check["population"])]
        before, after = row["pre_value"], row["pan_value"]
        recomputed = after / before if kinds[check["metric_id"]] == "rate ratio" else after - before
        assert abs(recomputed - check["python"]) <= check["tolerance"], (check["metric_id"], check["population"])


def test_pivot_table_reads_the_whole_records_table(book):
    source = book["Pivot"]._pivots[0].cache.cacheSource.worksheetSource
    assert (source.sheet, source.ref) == ("Made_up_records", book["Made_up_records"].tables["Records"].ref)


def test_workbook_carries_no_local_paths_or_personal_details(book):
    with zipfile.ZipFile(excel.PATH) as archive:
        text = "".join(archive.read(name).decode("utf-8", "ignore") for name in archive.namelist())
    assert [needle for needle in ("/Users/", "/home/", "/private/", "C:\\", "absPath", "lastModifiedBy") if needle in text] == []
    assert book.properties.creator == "plc/excel.py"


def test_power_query_names_real_files_and_columns(facts):
    script = (excel.PATH.parent / "power_query.pq").read_text(encoding="utf-8")
    assert all((excel.BI / name).exists() for name in re.findall(r'Read\("([\w.]+)"\)', script))
    typed = re.findall(r'\{"(\w+)", type', script)
    assert typed and set(typed) <= set(facts.columns)
