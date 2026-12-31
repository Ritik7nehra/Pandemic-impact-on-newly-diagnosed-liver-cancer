# BI tools and cloud

The same aggregate figures, keyed on the same metric IDs (M01 to M26), for three tools. Everything here is made from [`reports/bi`](../reports/bi), in which counts from 1 to 4 are already hidden. No record-level study data is read.

| Tool | Files | Status |
|---|---|---|
| Tableau | [`tableau/`](tableau): a packaged workbook with a dashboard and a table of every measure | Opened and checked in Tableau Desktop Public Edition 2026.3.3 on macOS. Not published. |
| Power BI | [`powerbi/`](powerbi) and the star schema in [`data/`](data) | **Untested.** Power BI Desktop needs Windows. |
| BigQuery | [`bigquery/`](bigquery): a dbt project | Builds and matches Python on DuckDB. **Not yet run in BigQuery.** |

## Rebuild

```bash
python -m plc.bi            # data files, Tableau table and made-up claim seeds
python -m plc.bi --check    # fail if a committed file is out of date
```

The workbook is rebuilt separately, because writing its data extract needs Tableau's Hyper API (about 80 MB):

```bash
pip install -r requirements-tableau.txt
python -m plc.bi --package
```

Tableau Desktop Public Edition only opens extracted data, which is why the workbook is a `.twbx` that carries the table, its extract and the workbook definition. Do not publish it to Tableau Public without deciding to: anything published there is visible to anyone, and can be copied before you remove it.
