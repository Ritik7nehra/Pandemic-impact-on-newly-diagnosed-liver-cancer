# Privacy and data handling

## What the data is

`covid-liver.csv` holds 450 referral-level rows. It has **no names, identifiers, dates of birth, postcodes or exact dates**. It does hold age, gender, clinical fields, outcome and the month of referral within a window.

The study authors published this dataset under CC BY 4.0 (see [DATA_NOTICE.md](../DATA_NOTICE.md)). The repository file matches the published spreadsheet cell for cell, and leaves out its record-number column. The authors' README says the study was approved as an audit by the NUTH Research and Development Department (Caldicott register 7606).

Open licensing does not remove re-identification risk: 334 of 450 rows are unique on age, gender, window and month alone, and five people are 90 or older. Someone who already knows these facts about a person could find their row. So this project treats rows as sensitive.

## Controls

| Control | Where |
|---------|-------|
| Dashboard and exports show aggregates only | `app.py`; row-level view needs `PLC_ALLOW_ROW_LEVEL=1` |
| Counts of 1-4 are hidden, with more cells hidden when one, or their total, could be worked out by subtraction | `plc/privacy.py` |
| A figure over both cancer types is hidden where it would give away one type's count by subtraction | `plc/privacy.py`, `tests/test_metrics_privacy.py` |
| A chart never picks its cover cells where a published metric would restore them | `plc/privacy.py`, `tests/test_metrics_privacy.py` |
| Filtered selections under 20 records show nothing | `app.py` |
| Once any record is filtered out, referrals are charted by quarter, so a month cannot be taken from the month for everyone | `app.py`, `plc/charts.py`, `tests/test_app.py` |
| The static HTML page embeds suppressed aggregates only. A test solves every figure in it together and requires that no count of 1-4 can be recovered | `plc/page.py`, `tests/test_dashboard.py` |
| Survival curves stop when under 10 remain at risk; the page's curve for all records also stops before one cancer type's number at risk falls to 1-4 | `plc/page.py`, `plc/charts.py` |
| Tests and AI demonstrations use fabricated records | `plc/synthetic.py` |
| The claims simulation uses only fabricated records and never reads the study files | `claims_sim/`, `tests/test_claims_sim.py` |
| The Excel workbook is built from the suppressed aggregate files and made-up records, and carries no local paths or personal metadata | `plc/excel.py`, `tests/test_excel.py` |
| The R check reads the source file and writes aggregates and model coefficients only; its container has no network access and mounts the repository read-only | `r/crosscheck.R`, `.github/workflows/ci.yml` |
| The control chart uses total referrals only and is not drawn if any month has 1-4 | `plc/spc.py`, `tests/test_spc.py` |
| Tableau, Power BI and BigQuery files are built only from the suppressed aggregate files; the cloud project has no path to the study file | `plc/bi.py`, `bi/bigquery/`, `tests/test_bi.py` |
| Writing the Tableau extract sends no usage data to Tableau | `plc/tableau.py` |
| The statistics report hides counts of 1-4 in its risk groups | `plc/models.py`, `tests/test_models.py` |
| The paper's small counts are not repeated, and the comparison with the paper is checked together with the charts and reports | `reference/published_values.csv`, `plc/publication.py`, `tests/test_dashboard.py`, `tests/test_study_data.py` |
| The row-level SQLite file is written to `build/`, which Git ignores | `plc/mart.py`, `.gitignore` |
| Streamlit usage statistics are turned off | `.streamlit/config.toml` |
| The dbt database (record-level and unsuppressed) is written to `dbt/target/`, which Git ignores | `dbt/profiles.yml`, `.gitignore` |
| dbt usage statistics and DuckDB extension downloads are turned off | `dbt/dbt_project.yml`, `dbt/profiles.yml` |

## What these controls do not do

- Suppression is not formal statistical disclosure control. Comparing different filter selections could still reveal a small group.
- A survival curve steps down month by month, so the number who died or were lost to follow-up in one month can be worked out and can be small.
- Counts of 1 to 4 in the paper's tables, and those that would let one be worked out, are marked `hidden` in `reference/published_values.csv` and in the comparison report. The paper still prints them, the CSVs here still contain them, and earlier commits still hold them.
- How many records are missing a field is reported as data quality, and is not hidden, so some of those counts, a few under 5, can be worked out from the charts and reports together. Cells for missing values are therefore never relied on to hide another count.
- Until 31 December 2026, a few small counts could be worked out by combining published figures (including the comparison with the paper), or in the app by comparing a chart of all patients with the same chart filtered to HCC. The current files and code close this; earlier commits still hold the old ones, and history has not been rewritten.
- A hosted copy has no login. The static page [on Hugging Face](https://huggingface.co/spaces/Ritik7nehra/liver-cancer-pandemic-dashboard) is public; it holds aggregates only.
- The data quality tab shows how many records each check flags, which can be 2 or 4. These count data problems, not a patient group. Setting the paper's counts beside the charts can split one such count by category.
- The raw and prepared CSVs are in the public repository and its history.

## The AI option

Off unless you run `python -m plc.narrative --llm`. The dashboard never calls a model.

- Sent: metric ID, population, metric name and definition, whether the value went up or down, and whether the interval includes no change.
- Not sent: any record, count, percentage or other value.
- By default the facts come from fabricated records. `--allow-real-aggregates` is required to describe the study data.
- API data retention depends on your organisation's settings and the model used; see [Anthropic's data retention documentation](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention).

## If you prefer not to redistribute rows

Removing the CSVs is a choice for the repository owner; nothing has been removed.

1. **Keep them (current).** Attribute the source, as `DATA_NOTICE.md` does.
2. **Delete them from the current tree** and download from the DOI before building. Old commits still contain them.
3. **Also rewrite history.** This breaks existing clones and forks, cannot recall copies already made, and needs a force push. Given the open licence, it is hard to justify.
