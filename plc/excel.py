"""Build the Excel workbook from the aggregate files and made-up records.

    python -m plc.excel          # write excel/liver_outcomes.xlsx
    python -m plc.excel --check  # fail if the committed workbook differs from a fresh build

The study's patient rows are never read. Study figures come from reports/bi/, where small
counts are already hidden, and every row-level record is fabricated by plc.synthetic.
"""
from __future__ import annotations

import argparse
import io
import math
from copy import copy
from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.pivot.cache import CacheDefinition, CacheField, CacheSource, SharedItems, WorksheetSource
from openpyxl.pivot.fields import Text
from openpyxl.pivot.table import DataField, FieldItem, Location, PivotField, PivotTableStyle, RowColField, TableDefinition
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.formula import ArrayFormula
from openpyxl.worksheet.table import Table, TableStyleInfo

from plc import config, metrics, synthetic, transform

PATH = config.ROOT / "excel" / "liver_outcomes.xlsx"
BI = config.ROOT / "reports" / "bi"
ROWS = 400
FIRST = 4  # first data row on the sheets that have a note above the header
BANNER = "MADE-UP RECORDS. These are not patients and say nothing about real care."
HIDDEN = "Hidden"

# Sheet column header and the prepared-data column it shows.
RECORD_COLUMNS = (
    ("Record", None), ("Cohort", "Cohort"), ("Cancer type", "Cancer_Type_Simple"), ("Age", "Age"), ("Gender", "Gender"),
    ("Presentation", "Mode_Presentation"), ("Tumour size (mm)", "Size"), ("Performance status", "PS"),
    ("Treatment", "Treatment_grps"), ("Treatment category", "Treatment_Category"),
    ("Months to treatment", "Time_MDM_1st_treatment"), ("Survival (months)", "Survival_Months"), ("Died", "Death_Flag"),
)
RECONCILED = ("M01", "M02", "M03", "M04", "M06", "M07", "M12", "M13", "M14", "M16", "M17", "M23", "M24", "M25")
SUBTRACTABLE = ("difference (points)", "difference of medians", "difference of means", "rate ratio")
FORMATS = {"count": "0", "%": "0.0", "mm": "0.0", "months": "0.00", "years": "0.0", "p-value": "0.0000", "hazard ratio": "0.00", "Cramer's V": "0.000"}
CHANGE_FORMATS = {"rate ratio": "0.00", "hazard ratio": "0.00", "association": "0.000", "test only": "0.0000"}

BOLD = Font(bold=True)
TITLE = Font(bold=True, size=14)
HEADER_FILL = PatternFill("solid", fgColor="DDE4EE")
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")


def made_up_records() -> pd.DataFrame:
    return transform.prepare_dataframe(synthetic.generate(rows=ROWS))


def _plain(value):
    """A value openpyxl can store: no NumPy types, blanks as None, whole numbers as integers."""
    if pd.isna(value):
        return None
    if isinstance(value, str):
        return value
    number = float(value)
    return int(number) if number.is_integer() else number


def _header(ws, row: int, names: list[str], widths: list[int]) -> None:
    for column, (name, width) in enumerate(zip(names, widths, strict=True), start=1):
        cell = ws.cell(row, column, name)
        cell.font, cell.fill = BOLD, HEADER_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions[cell.column_letter].width = width


def _about(ws, cohorts: pd.DataFrame) -> None:
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 22, 100
    ws["A1"], ws["A1"].font = "Liver cancer outcomes workbook", TITLE
    windows = "; ".join(f"{r.cohort}: {r.window_start} to {r.window_end}" for r in cohorts.dropna().itertuples())
    rows = [
        ("Built by", "python -m plc.excel. Edit the script, not this file."),
        ("Cohorts", windows),
        ("Study figures", "Aggregates of the published dataset, with counts from 1 to 4 hidden. No patient rows are in this workbook."),
        ("Made-up records", "Fabricated by plc.synthetic to show formulas and a PivotTable. They are not patients."),
        ("Source", "Geh and Reeves, Newcastle DATASET PLC 2019-2021, doi:10.25405/data.ncl.19590727.v2, CC BY 4.0. Not reviewed or endorsed by the authors."),
        ("", ""),
        ("Sheet", "Contents"),
        ("Lookup", "Pick a metric and population to see its definition and values (XLOOKUP)."),
        ("Study_metrics", "Study aggregates by metric ID, population and cohort."),
        ("Definitions", "What each metric ID means."),
        ("Reconciliation", "Excel formulas recomputed and compared with the Python values."),
        ("Pivot", "PivotTable of the made-up records."),
        ("Made_up_records", BANNER),
    ]
    for index, (label, text) in enumerate(rows, start=3):
        ws.cell(index, 1, label).font = BOLD
        ws.cell(index, 2, text).alignment = Alignment(wrap_text=True, vertical="top")
    ws.cell(9, 2).font = BOLD


def _definitions(ws, dim: pd.DataFrame) -> None:
    names = ["Metric ID", "Metric", "Definition", "Unit", "Change column holds", "Method"]
    _header(ws, 1, names, [10, 40, 90, 14, 22, 38])
    for row, record in enumerate(dim.itertuples(), start=2):
        for column, value in enumerate((record.metric_id, record.name, record.definition, record.unit, record.change_row_holds, record.method), start=1):
            ws.cell(row, column, value).alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "B2"


def _definition(key: str, column: str, last: int) -> str:
    return f"_xlfn.XLOOKUP({key},Definitions!$A$2:$A${last},Definitions!${column}$2:${column}${last})"


def study_rows(facts: pd.DataFrame) -> list[dict]:
    """One row per metric and population; hidden cells carry the word Hidden instead of a number."""
    rows = []
    for (metric_id, population), group in facts.groupby(["metric_id", "population"], sort=False):
        row = {"metric_id": metric_id, "population": population}
        by_cohort = {r["cohort"]: r for r in group.to_dict("records")}
        for prefix, cohort, fields in (
            ("pre", config.PRE, ("value", "numerator", "denominator")),
            ("pan", config.PAN, ("value", "numerator", "denominator")),
            ("change", metrics.CHANGE, ("value", "ci_low", "ci_high")),
        ):
            record = by_cohort.get(cohort)
            for field in fields:
                if record is None:
                    row[f"{prefix}_{field}"] = None
                else:
                    row[f"{prefix}_{field}"] = HIDDEN if record["suppressed"] else _plain(record[field])
        rows.append(row)
    return rows


def _study(ws, rows: list[dict], dim: pd.DataFrame) -> None:
    last_definition = len(dim) + 1
    ws["A1"] = "Published study data, aggregated. 'Hidden' marks a count from 1 to 4, or a cell that would give one away. Source: reports/bi/fact_metric.csv."
    names = [
        "Key", "Metric ID", "Metric", "Population", "Unit", "Pre-pandemic", "Pre n", "Pre N", "Pandemic", "Pandemic n", "Pandemic N",
        "Change", "Change CI low", "Change CI high", "Change holds",
    ]
    _header(ws, FIRST - 1, names, [16, 10, 38, 11, 13, 13, 8, 8, 13, 11, 11, 11, 13, 13, 22])
    units = dict(zip(dim["metric_id"], dim["unit"], strict=True))
    changes = dict(zip(dim["metric_id"], dim["change_row_holds"], strict=True))
    for index, row in enumerate(rows, start=FIRST):
        values = [
            f'=B{index}&"|"&D{index}', row["metric_id"], "=" + _definition(f"B{index}", "B", last_definition), row["population"],
            "=" + _definition(f"B{index}", "D", last_definition),
            row["pre_value"], row["pre_numerator"], row["pre_denominator"], row["pan_value"], row["pan_numerator"], row["pan_denominator"],
            row["change_value"], row["change_ci_low"], row["change_ci_high"], "=" + _definition(f"B{index}", "E", last_definition),
        ]
        for column, value in enumerate(values, start=1):
            ws.cell(index, column, value)
        for column in (6, 9):
            ws.cell(index, column).number_format = FORMATS.get(units[row["metric_id"]], "General")
        for column in (12, 13, 14):
            ws.cell(index, column).number_format = CHANGE_FORMATS.get(changes[row["metric_id"]], "0.00")
    ws.freeze_panes = f"C{FIRST}"


def _keys(last: int, column: str) -> tuple[str, str]:
    return f"Study_metrics!$A${FIRST}:$A${last}", f"Study_metrics!${column}${FIRST}:${column}${last}"


def _lookup(ws, study_last: int, definition_last: int) -> None:
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 24, 90
    ws["A1"], ws["A1"].font = "Look up a metric", TITLE
    for row, label, value in ((3, "Metric ID", "M02"), (4, "Population", "All PLC")):
        ws.cell(row, 1, label).font = BOLD
        cell = ws.cell(row, 2, value)
        cell.fill, cell.font = INPUT_FILL, Font(color="0000FF")
    ws["C3"] = "Choose from the lists in the yellow cells."
    for formula, target in ((f"=Definitions!$A$2:$A${definition_last}", "B3"), ('"' + ",".join(config.POPULATIONS) + '"', "B4")):
        validation = DataValidation(
            type="list", formula1=formula, allow_blank=False, showErrorMessage=True, errorTitle="Not in the list", error="Choose a value from the list."
        )
        ws.add_data_validation(validation)
        validation.add(target)

    for row, label, column in ((6, "Metric", "B"), (7, "Definition", "C"), (8, "Unit", "D"), (9, "Change holds", "E")):
        ws.cell(row, 1, label).font = BOLD
        ws.cell(row, 2, f'=_xlfn.XLOOKUP($B$3,Definitions!$A$2:$A${definition_last},Definitions!${column}$2:${column}${definition_last},"Unknown metric")')
        ws.cell(row, 2).alignment = Alignment(wrap_text=True, vertical="top", horizontal="left")

    for row, label, column in ((11, "Pre-pandemic", "F"), (12, "Pandemic", "I"), (13, "Change", "L"), (14, "Change CI low", "M"), (15, "Change CI high", "N")):
        keys, values = _keys(study_last, column)
        found = f'_xlfn.XLOOKUP($B$3&"|"&$B$4,{keys},{values},"Not computed for this population")'
        ws.cell(row, 1, label).font = BOLD
        ws.cell(row, 2, f'=IF({found}="","Not applicable",{found})')
        ws.cell(row, 2).number_format = "0.00"
        ws.cell(row, 2).alignment = Alignment(horizontal="left")


def _records(ws, clean: pd.DataFrame) -> dict[str, list]:
    ws["A1"], ws["A1"].font = BANNER, Font(bold=True, color="C00000")
    names = [name for name, _ in RECORD_COLUMNS]
    _header(ws, FIRST - 1, names, [11, 14, 12, 7, 8, 14, 16, 18, 15, 24, 20, 18, 7])
    written: dict[str, list] = {name: [] for name in names}
    for offset, record in enumerate(clean.to_dict("records")):
        for column, (name, source) in enumerate(RECORD_COLUMNS, start=1):
            value = f"SIM-{offset + 1:04d}" if source is None else _plain(record[source])
            ws.cell(FIRST + offset, column, value)
            written[name].append(value)
    table = Table(displayName="Records", ref=f"A{FIRST - 1}:M{FIRST + len(clean) - 1}")
    table.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True)
    ws.add_table(table)
    ws.freeze_panes = f"B{FIRST}"
    return written


def _pivot(ws, records: dict[str, list]) -> None:
    ws["A1"] = "Made-up records counted by presentation route and cohort. This is a PivotTable: refresh it after changing the records."
    ws.column_dimensions["A"].width = 18
    for letter in "BCD":
        ws.column_dimensions[letter].width = 15
    names = list(records)
    on_rows, on_columns, counted = names.index("Presentation"), names.index("Cohort"), names.index("Record")
    items = {on_rows: sorted({v for v in records[names[on_rows]] if v is not None}), on_columns: list(config.COHORTS)}

    cache = CacheDefinition(
        cacheSource=CacheSource(type="worksheet", worksheetSource=WorksheetSource(ref=f"A{FIRST - 1}:M{FIRST + ROWS - 1}", sheet="Made_up_records")),
        cacheFields=[
            CacheField(name=name, sharedItems=SharedItems(_fields=[Text(v=v) for v in items[index]]) if index in items else SharedItems())
            for index, name in enumerate(names)
        ],
        refreshOnLoad=True, createdVersion=6, refreshedVersion=6, minRefreshableVersion=3,
    )
    fields = []
    for index in range(len(names)):
        if index in items:
            fields.append(PivotField(
                axis="axisRow" if index == on_rows else "axisCol", showAll=False,
                items=[FieldItem(x=i) for i in range(len(items[index]))] + [FieldItem(t="default")],
            ))
        else:
            fields.append(PivotField(dataField=index == counted, showAll=False))
    pivot = TableDefinition(
        name="RecordsByRouteAndCohort", cacheId=1, dataCaption="Values", rowHeaderCaption="Presentation", colHeaderCaption="Cohort",
        location=Location(ref=f"A3:D{3 + len(items[on_rows]) + 2}", firstHeaderRow=1, firstDataRow=2, firstDataCol=1),
        pivotFields=fields, rowFields=[RowColField(x=on_rows)], colFields=[RowColField(x=on_columns)],
        dataFields=[DataField(name="Records", fld=counted, subtotal="count")],
        pivotTableStyleInfo=PivotTableStyle(name="PivotStyleLight16", showRowHeaders=True, showColHeaders=True, showLastColumn=True),
        createdVersion=6, updatedVersion=6, minRefreshableVersion=3,
    )
    pivot.cache = cache
    ws.add_pivot(pivot)


def _made_up_formula(metric_id: str, population: str, cohort: str) -> str:
    """The metric as an Excel formula over the made-up records, written independently of plc.metrics."""
    cols = {name: f"Made_up_records!${letter}${FIRST}:${letter}${FIRST + ROWS - 1}" for letter, (name, _) in zip("ABCDEFGHIJKLM", RECORD_COLUMNS, strict=True)}
    in_type = "" if population == metrics.ALL else f',{cols["Cancer type"]},"{population}"'
    mask = f'({cols["Cohort"]}="{cohort}")' + ("" if population == metrics.ALL else f'*({cols["Cancer type"]}="{population}")')

    def count(*criteria: tuple[str, str]) -> str:
        extra = "".join(f",{cols[name]},{test}" for name, test in criteria)
        return f'COUNTIFS({cols["Cohort"]},"{cohort}"{in_type}{extra})'

    def median(name: str, *conditions: str) -> str:
        keep = mask + f'*({cols[name]}<>"")' + "".join(conditions)
        return f"MEDIAN(IF({keep},{cols[name]}))"

    def percent(part: str, whole: str) -> str:
        return f"100*{part}/{whole}"

    routes = {"M02": "Symptomatic", "M03": "Surveillance", "M04": "Incidental"}
    if metric_id == "M01":
        formula = count()
    elif metric_id in routes:
        formula = percent(count(("Presentation", f'"{routes[metric_id]}"')), count())
    elif metric_id == "M06":
        formula = median("Tumour size (mm)")
    elif metric_id == "M07":
        formula = f'AVERAGEIFS({cols["Tumour size (mm)"]},{cols["Cohort"]},"{cohort}"{in_type})'
    elif metric_id in ("M12", "M13"):
        category = "Curative intent" if metric_id == "M12" else "Supportive care"
        formula = percent(count(("Treatment category", f'"{category}"')), count(("Treatment", '"<>"')))
    elif metric_id == "M14":
        treatment, wait = cols["Treatment"], cols["Months to treatment"]
        formula = median("Months to treatment", f'*({treatment}<>"")', f'*({treatment}<>"Supportive care")', f"*({wait}>=0)")
    elif metric_id in ("M16", "M17"):
        horizon = 6 if metric_id == "M16" else 9
        alive = f'({count(("Survival (months)", chr(34) + f">{horizon}" + chr(34)))}+{count(("Survival (months)", str(horizon)), ("Died", "0"))})'
        formula = percent(alive, count())
    elif metric_id == "M23":
        formula = median("Age")
    elif metric_id == "M24":
        formula = percent(count(("Performance status", '"<=1"')), count(("Performance status", '"<>"')))
    elif metric_id == "M25":
        formula = percent(count(("Gender", '"M"')), count())
    else:
        raise KeyError(metric_id)
    return "=" + formula


def checks(clean: pd.DataFrame, rows: list[dict], dim: pd.DataFrame) -> list[dict]:
    """Every reconciliation row: the Excel formula, the Python value and the difference allowed."""
    table = metrics.compute(clean)  # made-up records, so nothing needs hiding
    out = []
    for metric_id in RECONCILED:
        for population in config.POPULATIONS:
            for cohort in config.COHORTS:
                out.append({
                    "source": "Made-up records", "metric_id": metric_id, "population": population, "cohort": cohort,
                    "formula": _made_up_formula(metric_id, population, cohort),
                    "python": float(metrics.get(table, metric_id, population, cohort)["value"]), "tolerance": 1e-9,
                })

    changes = dict(zip(dim["metric_id"], dim["change_row_holds"], strict=True))
    last = FIRST + len(rows) - 1
    for row in rows:
        kind = changes[row["metric_id"]]
        needed = (row["pre_value"], row["pan_value"], row["change_value"])
        if kind not in SUBTRACTABLE or not all(isinstance(v, (int, float)) for v in needed):
            continue
        key = f'"{row["metric_id"]}|{row["population"]}"'
        before, after = (f"_xlfn.XLOOKUP({key},{_keys(last, c)[0]},{_keys(last, c)[1]})" for c in ("F", "I"))
        operator = "/" if kind == "rate ratio" else "-"
        out.append({
            "source": "Study aggregates: change", "metric_id": row["metric_id"], "population": row["population"], "cohort": metrics.CHANGE,
            "formula": f"={after}{operator}{before}", "python": float(row["change_value"]), "tolerance": 0.0002,
        })
    return out


def _reconciliation(ws, rows: list[dict]) -> None:
    first, last = 7, 6 + len(rows)
    ws["A1"], ws["A1"].font = "Reconciliation: Excel against Python", TITLE
    ws["A2"], ws["B2"] = "Rows checked", f"=COUNTA(I{first}:I{last})"
    ws["A3"], ws["B3"] = "Mismatches", f'=COUNTIF(I{first}:I{last},"NO")'
    ws["A2"].font = ws["A3"].font = ws["B3"].font = BOLD
    ws["A4"] = (
        "Made-up rows are recomputed from the records by formula, with Python values from plc.metrics. "
        "Study rows subtract (or divide) the two cohort values; their tolerance covers rounding to 4 decimals in the CSV."
    )
    names = ["Source", "Metric ID", "Population", "Cohort", "Excel", "Python", "Difference", "Tolerance", "Match"]
    _header(ws, first - 1, names, [26, 10, 11, 14, 13, 13, 13, 11, 8])
    for index, row in enumerate(rows, start=first):
        formula = row["formula"]
        if formula.startswith("=MEDIAN(IF("):
            formula = ArrayFormula(f"E{index}", formula)
        values = [
            row["source"], row["metric_id"], row["population"], row["cohort"], formula, row["python"],
            f"=E{index}-F{index}", row["tolerance"], f'=IF(ABS(G{index})<=H{index},"yes","NO")',
        ]
        for column, value in enumerate(values, start=1):
            ws.cell(index, column, value)
        for column, number_format in ((5, "0.0000"), (6, "0.0000"), (7, "0.0E+00"), (8, "0E+00")):
            ws.cell(index, column).number_format = number_format
    red = CellIsRule(operator="equal", formula=['"NO"'], fill=PatternFill("solid", bgColor="F4B6B6"))
    ws.conditional_formatting.add(f"I{first}:I{last}", red)
    ws.freeze_panes = f"A{first}"


def build() -> Workbook:
    facts = pd.read_csv(BI / "fact_metric.csv")
    dim = pd.read_csv(BI / "dim_metric.csv")
    cohorts = pd.read_csv(BI / "dim_cohort.csv")
    clean = made_up_records()
    rows = study_rows(facts)

    wb = Workbook()
    wb.active.title = "About"
    for name in ("Lookup", "Study_metrics", "Definitions", "Reconciliation", "Pivot", "Made_up_records"):
        wb.create_sheet(name)

    _about(wb["About"], cohorts)
    _definitions(wb["Definitions"], dim)
    _study(wb["Study_metrics"], rows, dim)
    _lookup(wb["Lookup"], FIRST + len(rows) - 1, len(dim) + 1)
    records = _records(wb["Made_up_records"], clean)
    _pivot(wb["Pivot"], records)
    _reconciliation(wb["Reconciliation"], checks(clean, rows, dim))

    for ws in wb.worksheets:
        ws.sheet_view.showGridLines = ws.title in ("Study_metrics", "Definitions", "Made_up_records", "Reconciliation")
        ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        for row in ws.iter_rows():
            for cell in row:
                font = copy(cell.font)
                font.name, font.family, font.scheme = "Arial", 2, None
                cell.font = font
    wb.calculation.fullCalcOnLoad = True
    wb.properties.creator = "plc/excel.py"
    wb.properties.created = wb.properties.modified = datetime(2026, 1, 1)
    return wb


def contents(source: Path | io.BytesIO) -> dict:
    """What a workbook says: values, formulas, tables and PivotTables, without styling or timestamps."""
    wb = load_workbook(source)
    out = {}
    for ws in wb.worksheets:
        cells = {}
        for row in ws.iter_rows():
            for cell in row:
                value = cell.value
                if isinstance(value, ArrayFormula):
                    value = ("array", value.ref, value.text)
                if value is not None:
                    cells[cell.coordinate] = value
        out[ws.title] = {
            "cells": cells,
            "tables": {name: table for name, table in ws.tables.items()},
            "pivots": [(p.name, p.location.ref, p.cache.cacheSource.worksheetSource.ref) for p in ws._pivots],
        }
    return out


def _same(a, b) -> bool:
    if isinstance(a, float) or isinstance(b, float):
        return isinstance(a, (int, float)) and isinstance(b, (int, float)) and math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    return a == b


def is_current(path: Path = PATH) -> bool:
    if not path.exists():
        return False
    fresh = io.BytesIO()
    build().save(fresh)
    return _same(contents(path), contents(fresh))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the Excel workbook from aggregates and made-up records.")
    parser.add_argument("--check", action="store_true", help="fail if the committed workbook differs from a fresh build")
    parser.add_argument("--output", type=Path, default=PATH)
    args = parser.parse_args(argv)
    if args.check:
        current = is_current(args.output)
        print("Workbook is up to date." if current else "Workbook is out of date: run `python -m plc.excel`.")
        return 0 if current else 1
    args.output.parent.mkdir(parents=True, exist_ok=True)
    build().save(args.output)
    print(f"Wrote {args.output.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
