"""Build the Tableau workbook by script, so it can be reviewed, tested and regenerated.

The packaged workbook (.twbx) holds the XML below, metrics.csv and an extract of the same
table. All of it is aggregated. Public Edition only opens data that has been extracted, and
writing the extract needs Tableau's Hyper API (requirements-tableau.txt).
"""
from __future__ import annotations

import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pandas as pd

from plc import config

BUILD = "2026.3.3 (20263.26.1214.1327)"  # the Tableau release the workbook was checked in
SOURCE = "federated.plcmetrics"
CONNECTION = "textscan.plcmetrics"
COLORS = {config.PRE: "#2a78d6", config.PAN: "#eb6834"}  # a pair that stays distinct with colour-blindness
FOOTNOTE = "Published study, aggregated. Counts from 1 to 4 are hidden. Differences between periods do not show cause."

WORKBOOK, TABLE, EXTRACT = "liver_outcomes.twb", "Data/metrics.csv", "Data/metrics.hyper"
REMOTE_TYPES = {"string": "129", "integer": "20", "real": "5"}  # OLE DB codes Tableau records per column
TYPES = {"cohort_order": "integer", "value": "real", "ci_low": "real", "ci_high": "real", "numerator": "real", "denominator": "real"}

SHEETS = (
    {"name": "Referrals", "title": "New referrals by period (M01)", "metrics": ("M01",), "populations": config.POPULATIONS,
     "mark": "Bar", "rows": ("value",), "cols": ("population", "cohort"), "format": "n#,##0;-#,##0"},
    {"name": "Presentation route", "title": "How cancer was found, % of referrals (M02 to M04)", "metrics": ("M02", "M03", "M04"),
     "populations": ("All PLC",), "mark": "Bar", "rows": ("value",), "cols": ("metric", "cohort"), "format": "n#,##0.0;-#,##0.0"},
    {"name": "Treatment intent", "title": "First treatment, % of those recorded (M12, M13)", "metrics": ("M12", "M13"),
     "populations": ("All PLC",), "mark": "Bar", "rows": ("value",), "cols": ("metric", "cohort"), "format": "n#,##0.0;-#,##0.0"},
    {"name": "All measures", "title": "Every measure by population and period", "metrics": (), "populations": config.POPULATIONS,
     "mark": "Text", "rows": ("metric", "population"), "cols": ("cohort",)},
)


def _instance(field: str) -> str:
    return f"[sum:{field}:qk]" if field == "value" else f"[none:{field}:nk]"


def _ref(field: str) -> str:
    return f"[{SOURCE}].{_instance(field)}"


def _column(parent: ET.Element, field: str) -> None:
    datatype = TYPES.get(field, "string")
    measure = datatype == "real"
    ET.SubElement(parent, "column", datatype=datatype, name=f"[{field}]", role="measure" if measure else "dimension",
                  type="quantitative" if measure else "ordinal" if datatype == "integer" else "nominal")


def _column_instance(parent: ET.Element, field: str) -> None:
    summed = field == "value"
    ET.SubElement(parent, "column-instance", column=f"[{field}]", derivation="Sum" if summed else "None", name=_instance(field),
                  pivot="key", type="quantitative" if summed else "nominal")


def _extract(source: ET.Element, fields: list[str]) -> None:
    extract = ET.SubElement(source, "extract", count="-1", enabled="true", units="records")
    connection = ET.SubElement(extract, "connection", {
        "access_mode": "readonly", "authentication": "auth-none", "author-locale": "en_US", "class": "hyper", "dbname": EXTRACT,
        "default-settings": "yes", "schema": "Extract", "tablename": "Extract", "username": "tableau_internal_user"})
    ET.SubElement(connection, "relation", name="Extract", table="[Extract].[Extract]", type="table")
    records = ET.SubElement(connection, "metadata-records")
    for ordinal, field in enumerate(fields):
        datatype = TYPES.get(field, "string")
        record = ET.SubElement(records, "metadata-record", {"class": "column"})
        for tag, text in (("remote-name", field), ("remote-type", REMOTE_TYPES[datatype]), ("local-name", f"[{field}]"),
                          ("parent-name", "[Extract]"), ("remote-alias", field), ("ordinal", str(ordinal)), ("local-type", datatype),
                          ("aggregation", "Count" if datatype == "string" else "Sum"), ("contains-null", "true")):
            ET.SubElement(record, tag).text = text


def _datasource(root: ET.Element, fields: list[str]) -> None:
    source = ET.SubElement(ET.SubElement(root, "datasources"), "datasource", caption="Liver cancer measures", inline="true",
                           name=SOURCE, version="18.1")
    connection = ET.SubElement(source, "connection", {"class": "federated"})
    named = ET.SubElement(ET.SubElement(connection, "named-connections"), "named-connection", caption="metrics", name=CONNECTION)
    ET.SubElement(named, "connection", {"class": "textscan", "directory": "Data", "filename": "metrics.csv", "password": "", "server": ""})
    relation = ET.SubElement(connection, "relation", connection=CONNECTION, name="metrics.csv", table="[metrics#csv]", type="table")
    columns = ET.SubElement(relation, "columns", {"character-set": "UTF-8", "header": "yes", "locale": "en_US", "separator": ","})
    for ordinal, field in enumerate(fields):
        ET.SubElement(columns, "column", datatype=TYPES.get(field, "string"), name=field, ordinal=str(ordinal))
    ET.SubElement(source, "aliases", enabled="yes")
    for field in fields:
        _column(source, field)
    _column_instance(source, "cohort")
    _extract(source, fields)
    encoding = ET.SubElement(ET.SubElement(ET.SubElement(source, "style"), "style-rule", element="mark"), "encoding",
                             attr="color", field=_instance("cohort"), type="palette")
    for cohort, color in COLORS.items():
        ET.SubElement(ET.SubElement(encoding, "map", to=color), "bucket").text = f'"{cohort}"'


def _keep(view: ET.Element, field: str, members: tuple[str, ...]) -> None:
    """A filter that keeps the listed values of one field."""
    keep = ET.SubElement(view, "filter", {"class": "categorical", "column": _ref(field)})
    parent = keep if len(members) == 1 else ET.SubElement(keep, "groupfilter", function="union")
    for member in members:
        ET.SubElement(parent, "groupfilter", function="member", level=_instance(field), member=f'"{member}"')


def _worksheet(parent: ET.Element, sheet: dict) -> None:
    worksheet = ET.SubElement(parent, "worksheet", name=sheet["name"])
    title = ET.SubElement(ET.SubElement(ET.SubElement(worksheet, "layout-options"), "title"), "formatted-text")
    ET.SubElement(title, "run").text = sheet["title"]
    table = ET.SubElement(worksheet, "table")
    view = ET.SubElement(table, "view")
    ET.SubElement(ET.SubElement(view, "datasources"), "datasource", caption="Liver cancer measures", name=SOURCE)

    text = sheet["mark"] == "Text"
    used = [*sheet["rows"], *sheet["cols"], "population"] + (["metric_id"] if sheet["metrics"] else []) + (["shown"] if text else [])
    used = list(dict.fromkeys(used))
    dependencies = ET.SubElement(view, "datasource-dependencies", datasource=SOURCE)
    for field in used:
        _column(dependencies, field)
    for field in used:
        _column_instance(dependencies, field)

    if sheet["metrics"]:
        _keep(view, "metric_id", sheet["metrics"])
    _keep(view, "population", sheet["populations"])
    order = ET.SubElement(view, "sort", {"class": "manual", "column": _ref("cohort"), "direction": "ASC"})
    dictionary = ET.SubElement(order, "dictionary")
    for cohort in config.COHORTS:
        ET.SubElement(dictionary, "bucket").text = f'"{cohort}"'
    slices = ET.SubElement(view, "slices")
    for field in (["metric_id"] if sheet["metrics"] else []) + ["population"]:
        ET.SubElement(slices, "column").text = _ref(field)
    ET.SubElement(view, "aggregation", value="true")

    style = ET.SubElement(table, "style")
    labels = ET.SubElement(style, "style-rule", element="worksheet")
    for scope in ("cols", "rows"):
        ET.SubElement(labels, "format", attr="display-field-labels", scope=scope, value="false")
    if not text:  # every bar carries its value, so the axis would only repeat it
        axis = ET.SubElement(style, "style-rule", element="axis")
        ET.SubElement(axis, "format", {"attr": "display", "class": "0", "field": _ref("value"), "scope": "rows", "value": "false"})
        cell = ET.SubElement(style, "style-rule", element="cell")
        ET.SubElement(cell, "format", attr="text-format", field=_ref("value"), value=sheet["format"])
    else:  # wide enough for "Hidden (small count)" and the measure names
        header = ET.SubElement(style, "style-rule", element="header")
        for field, width in (("metric", "300"), ("population", "80")):
            ET.SubElement(header, "format", attr="width", field=_ref(field), value=width)
        cell = ET.SubElement(style, "style-rule", element="cell")
        ET.SubElement(cell, "format", attr="width", field=_ref("cohort"), value="170")
    pane = ET.SubElement(ET.SubElement(table, "panes"), "pane", {"selection-relaxation-option": "selection-relaxation-allow"})
    ET.SubElement(ET.SubElement(pane, "view"), "breakdown", value="auto")
    ET.SubElement(pane, "mark", {"class": sheet["mark"]})
    encodings = ET.SubElement(pane, "encodings")
    if not text:
        ET.SubElement(encodings, "color", column=_ref("cohort"))
    ET.SubElement(encodings, "text", column=_ref("shown" if text else "value"))
    if not text:
        rule = ET.SubElement(ET.SubElement(pane, "style"), "style-rule", element="mark")
        ET.SubElement(rule, "format", attr="mark-labels-show", value="true")

    def shelf(fields: tuple[str, ...]) -> str:
        return _ref(fields[0]) if len(fields) == 1 else f"({_ref(fields[0])} / {_ref(fields[1])})"

    ET.SubElement(table, "rows").text = shelf(sheet["rows"])
    ET.SubElement(table, "cols").text = shelf(sheet["cols"])


def _dashboard(root: ET.Element) -> None:
    dashboard = ET.SubElement(ET.SubElement(root, "dashboards"), "dashboard", name="Overview")
    ET.SubElement(dashboard, "style")
    ET.SubElement(dashboard, "size", maxheight="800", maxwidth="1200", minheight="800", minwidth="1200")
    zones = ET.SubElement(dashboard, "zones")

    def zone(parent: ET.Element, number: int, x: int, y: int, w: int, h: int, **extra: str) -> ET.Element:
        return ET.SubElement(parent, "zone", {"h": str(h), "id": str(number), "w": str(w), "x": str(x), "y": str(y), **extra})

    outer = zone(zones, 1, 0, 0, 100000, 100000, **{"type-v2": "layout-basic"})
    heading = zone(outer, 2, 0, 0, 100000, 8000, **{"type-v2": "text"})
    words = ET.SubElement(heading, "formatted-text")
    ET.SubElement(words, "run", bold="true", fontsize="15").text = "Newly diagnosed primary liver cancer, before and during the pandemic"
    ET.SubElement(words, "run").text = "\n" + FOOTNOTE
    zone(outer, 3, 0, 8000, 100000, 44000, name="Referrals")
    zone(outer, 4, 0, 52000, 60000, 48000, name="Presentation route")
    zone(outer, 5, 60000, 52000, 40000, 48000, name="Treatment intent")


def _windows(root: ET.Element) -> None:
    windows = ET.SubElement(root, "windows")
    overview = ET.SubElement(windows, "window", {"class": "dashboard", "maximized": "true", "name": "Overview"})
    viewpoints = ET.SubElement(overview, "viewpoints")
    for name in ("Referrals", "Presentation route", "Treatment intent"):
        ET.SubElement(ET.SubElement(viewpoints, "viewpoint", name=name), "zoom", type="entire-view")
    ET.SubElement(overview, "active", id="-1")
    for sheet in SHEETS:
        cards = ET.SubElement(ET.SubElement(windows, "window", {"class": "worksheet", "name": sheet["name"]}), "cards")
        left = ET.SubElement(ET.SubElement(cards, "edge", name="left"), "strip", size="160")
        for card in ("pages", "filters", "marks"):
            ET.SubElement(left, "card", type=card)
        top = ET.SubElement(cards, "edge", name="top")
        for size, card in (("2147483647", "columns"), ("2147483647", "rows"), ("31", "title")):
            ET.SubElement(ET.SubElement(top, "strip", size=size), "card", type=card)


def workbook(metrics_table: pd.DataFrame) -> str:
    root = ET.Element("workbook", {"original-version": "18.1", "source-build": BUILD, "source-platform": "mac", "version": "18.1"})
    ET.SubElement(root, "preferences")
    _datasource(root, list(metrics_table.columns))
    worksheets = ET.SubElement(root, "worksheets")
    for sheet in SHEETS:
        _worksheet(worksheets, sheet)
    _dashboard(root)
    _windows(root)
    ET.indent(root, space="  ")
    return "<?xml version='1.0' encoding='utf-8' ?>\n" + ET.tostring(root, encoding="unicode") + "\n"


def write_extract(path: Path, table: pd.DataFrame) -> None:
    """Write the table to a .hyper file. Needs tableauhyperapi; sends no usage data."""
    from tableauhyperapi import Connection, CreateMode, HyperProcess, Inserter, Nullability, SqlType, TableDefinition, TableName, Telemetry

    kinds = {"string": SqlType.text, "integer": SqlType.big_int, "real": SqlType.double}
    columns = [TableDefinition.Column(name, kinds[TYPES.get(name, "string")](), Nullability.NULLABLE) for name in table.columns]
    rows = table.astype(object).where(table.notna(), None).to_numpy().tolist()
    with tempfile.TemporaryDirectory() as logs, HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU, parameters={"log_dir": logs}) as hyper:
        with Connection(hyper.endpoint, str(path), CreateMode.CREATE_AND_REPLACE) as connection:
            connection.catalog.create_schema("Extract")
            definition = TableDefinition(TableName("Extract", "Extract"), columns)
            connection.catalog.create_table(definition)
            with Inserter(connection, definition) as inserter:
                inserter.add_rows(rows)
                inserter.execute()


def package(path: Path, table: pd.DataFrame, csv_text: str) -> None:
    """Zip the workbook, the table and its extract into a .twbx."""
    with tempfile.TemporaryDirectory() as folder:
        extract = Path(folder) / "metrics.hyper"
        write_extract(extract, table)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, data in ((WORKBOOK, workbook(table).encode()), (TABLE, csv_text.encode()), (EXTRACT, extract.read_bytes())):
                entry = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))  # fixed, so no local time is recorded
                entry.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(entry, data)


def stale(path: Path, table: pd.DataFrame, csv_text: str) -> bool:
    """Whether the committed package no longer matches. Needs no extra library."""
    if not path.exists():
        return True
    with zipfile.ZipFile(path) as archive:
        if sorted(archive.namelist()) != sorted((WORKBOOK, TABLE, EXTRACT)):
            return True
        return archive.read(WORKBOOK).decode() != workbook(table) or archive.read(TABLE).decode() != csv_text
