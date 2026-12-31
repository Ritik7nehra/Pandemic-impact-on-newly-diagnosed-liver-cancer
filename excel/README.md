# Excel workbook

[liver_outcomes.xlsx](liver_outcomes.xlsx) holds aggregate study figures (counts from 1 to 4 hidden) and 400 made-up records. No patient rows are in it. Rebuild it with:

```bash
python -m plc.excel
```

It needs `requirements-dev.txt`. `python -m plc.excel --check` confirms the committed file still matches the script.

| Sheet | Shows |
|-------|-------|
| Lookup | XLOOKUP by metric ID and population, from drop-down lists |
| Study_metrics | Aggregates from `reports/bi/`, with names and units looked up |
| Definitions | The metric catalogue |
| Reconciliation | COUNTIFS, AVERAGEIFS, MEDIAN and XLOOKUP formulas against the Python values |
| Pivot | PivotTable of the made-up records by presentation route and cohort |
| Made_up_records | Fabricated records, labelled as such |

Formula results are calculated when Excel opens the file, so viewers that do not calculate show those cells empty.

## Checked in Excel

Microsoft Excel 16.118.1 on macOS, 30 December 2026:

- The workbook opened with no repair prompt, before and after the last change (drop-down error message and PivotTable column order).
- Reconciliation: 134 rows checked, 0 mismatches, calculated by Excel. Read before that last change, which left the formulas alone.
- Lookup: a normal metric, a hidden value, a metric with no cohort values and a population it is not computed for each showed the expected text.
- PivotTable: built by the script and filled by Excel, 221 pre-pandemic and 179 pandemic records, 400 in total.

Not checked: the on-screen layout of Study_metrics, Definitions and Made_up_records, other Excel versions, Excel on Windows, and the message shown for a value outside a drop-down list. CI compares the file with the script but cannot calculate Excel formulas.

## Power Query (file import and refresh untested)

[power_query.pq](power_query.pq) imports the BI CSV files. **Importing the files and refreshing have not been tested.**

On 30 December 2026, in Excel 16.118.1 on macOS, a copy of the script with `File.Contents(Folder & name)` replaced by CSV rows written into the script ran and loaded to a sheet. It returned 7 rows and 13 columns: the metric names and units joined on, empty cells left empty and `suppressed` read as TRUE or FALSE. Run against the real folder, Excel asked for file access; that was not granted, so the query stopped with "Access to the path is denied".

1. In Excel, choose Data > Get Data (Power Query) > Get Data (Power Query)..., then Blank query.
2. Open the query's Advanced Editor, paste the script and set `Folder` to your copy of `reports/bi/`.
3. Load the result to a sheet, then use Data > Refresh All. Excel asks you to allow access to the CSV files when the query first reads them.

Do not commit a workbook after adding the query: it stores your folder path.
