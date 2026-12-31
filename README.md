# COVID-19 and newly diagnosed liver cancer

A clinical outcomes and service-impact analytics project. It asks how referrals, presentation, disease extent, treatment and survival for primary liver cancer differed between the year before the pandemic and its first year, at one UK regional centre (Newcastle-upon-Tyne Hospitals HPB multidisciplinary team, MDT).

It takes a published dataset from question to cohort definition, data checks, analysis and stakeholder reporting. It is descriptive: it does not show that the pandemic caused any change, and it is not for clinical decisions.

## What the data shows

| Finding | Before → during | Difference (95% CI) | Metric |
|---------|-----------------|---------------------|--------|
| Hepatocellular carcinoma (HCC) referrals | 190 → 120 | rate ratio 0.63 (0.50 to 0.80) | M01 |
| HCC presenting with symptoms | 24% → 40% | +15.8 points (5.2 to 26.3) | M02 |
| HCC mean tumour size | 48.3 → 60.0 mm | +11.7 mm (1.4 to 22.0) | M07 |
| HCC median tumour size | 37 → 44 mm | +7 mm (-4 to 18) | M06 |
| Intrahepatic cholangiocarcinoma (ICC) at stage IV | 56% → 83% | +26.8 points (11.5 to 40.2) | M08 |
| HCC alive at 9 months | 63% → 60% | -2.6 points (-13.7 to 8.3) | M17 |
| ICC alive at 9 months | 55% → 34% | -20.9 points (-35.8 to -4.3) | M17 |

These are exploratory comparisons. After Holm correction for 30 tests, only the fall in referrals (all and HCC), the change in ICC TNM stage distribution and the shorter wait to treatment (all and HCC) stay below 0.05. Treat the rest as leads to check. Full text: [analysis_summary.md](analysis_summary.md).

Of 170 values taken from the [published study](https://doi.org/10.1136/bmjgast-2021-000794), 161 are reproduced and 9 differ, 4 of them without a known reason ([details](docs/analysis_plan.md#comparison-with-the-published-study)).

## How it fits together

```mermaid
flowchart LR
    A[Source CSV] --> B[Quality checks] --> C[Derived fields] --> D[Metrics M01-M26] --> E[Suppression]
    E --> F[Reports and BI CSVs]
    E --> G[Narrative]
    C --> H[Dashboard and static page]
    C --> I[SQLite mart]
    C --> K[Models and study design]
    A --> L[R cross-check]
    L -. compared .- D
    L -. compared .- K
    A --> J[dbt models on DuckDB]
    J -. compared by tests .- D
```

| Path | Contents |
|------|----------|
| `plc/` | Pipeline, checks, statistics, metrics, suppression, charts, narrative |
| `app.py` | Streamlit dashboard |
| `prepare_data.py`, `run_analysis.py`, `generate_static_dashboard.py` | Command-line builds |
| `sql/` | Star schema, metric queries and analysis queries |
| `dbt/` | Optional dbt models and data tests on DuckDB |
| `r/` | R script that recomputes the survival and regression results |
| `reports/` | Generated data-quality, statistics and published-value reports, R results, BI CSVs |
| `reference/published_values.csv` | Figures transcribed from the study |
| `tests/` | Automated tests |
| `docs/` | Requirements, methods, traceability, privacy, data model |

## Quick start

Needs Python 3.11 (the version tested).

```bash
python -m venv .venv
```

```bash
source .venv/bin/activate
```

On Windows use `.venv\Scripts\activate` instead.

```bash
python -m pip install -r requirements.txt
```

```bash
streamlit run app.py
```

## Commands

Install `requirements-dev.txt` first for tests and lint.

| Task | Command |
|------|---------|
| Rebuild prepared data and data dictionary | `python prepare_data.py` |
| Rebuild reports and lineage | `python run_analysis.py` |
| Check committed reports are current | `python run_analysis.py --check` |
| Rebuild the static HTML page (aggregates only) | `python generate_static_dashboard.py` |
| Build the SQL mart and run the queries | `python -m plc.mart --run-queries` |
| Build and test the dbt models ([needs its own environment](docs/data_model.md#dbt-models-on-duckdb)) | `cd dbt && dbt build` |
| Make fabricated records | `python -m plc.synthetic` |
| Rewrite the control chart results | `python -m plc.spc` |
| Run the claims and quality measure simulation | `python -m claims_sim` |
| Recompute the results in R (needs Docker) | `docker run --rm --network none -v "$PWD:/work:ro" -v "$PWD/reports:/out" -w /work rocker/r-ver:4.6.2 Rscript r/crosscheck.R /out/r_crosscheck.csv` |
| Compare those R results with Python | `python -m plc.crosscheck` |
| Rebuild the statistics report | `python -m plc.models` |
| Rebuild the Excel workbook (needs `requirements-dev.txt`) | `python -m plc.excel` |
| Rebuild the BI data files and made-up cloud seeds | `python -m plc.bi` |
| Rebuild the Tableau workbook (needs `requirements-tableau.txt`) | `python -m plc.bi --package` |
| Build the cloud models locally (needs `requirements-bigquery.txt` or `requirements-dbt.txt`) | `cd bi/bigquery && dbt build --profiles-dir .` |
| Write the narrative (no AI) | `python -m plc.narrative` |
| Compare the data with the authors' spreadsheet (download it first) | `python -m plc.source path/to/published.xlsx` |
| Run tests | `python -m pytest` |
| Lint | `ruff check .` |
| Run the notebook | `python -m pip install -r requirements-notebook.txt`, then open `liver_cancer_eda.ipynb` |

## Cohort definitions

| Item | Definition |
|------|------------|
| Population | New primary liver cancer referrals to the HPB MDT, one row each |
| Index date | First MDT discussion |
| Pre-pandemic | March 2019 to February 2020 |
| Pandemic | March 2020 to February 2021 |
| Survival censored | 29 November 2021 |
| Cancer type | `Cancer` flag: Y = HCC, N = ICC |
| Exclusions | None applied by this project |

`Month` in the source counts from the start of the window, so 1 is March. Assumptions, denominators and requirements are in [docs/requirements.md](docs/requirements.md).

## Data dictionary

[data_dictionary.csv](data_dictionary.csv) lists all 46 columns of the prepared data: source or derived, type, expected values, origin and description. [docs/lineage.md](docs/lineage.md) traces source fields to metrics and dashboard tabs.

## Example questions

| Question | Where to look |
|----------|---------------|
| Did fewer people get referred, and in which cancer type? | Overview tab, M01 |
| Were patients arriving through different routes? | Pandemic impact tab, M02-M05 |
| Were tumours larger or later-stage? | Pandemic impact tab, M06-M10 |
| Did first treatment or waiting time change? | Treatment and survival tab, M12-M14 |
| Did survival differ once follow-up is accounted for? | Treatment and survival tab, M16-M22 |
| Did surveillance adherence change? | Surveillance tab, M15 |
| Was the monthly fall in referrals more than ordinary variation? | Quality improvement tab, M01 |
| Which fields limit the conclusions? | Data quality and export tab |

## How results are checked

- Schema, range, duplicate and consistency checks before analysis, and source-to-derived reconciliation after ([reports/data_quality.md](reports/data_quality.md)).
- Statistics compared with textbook values and independent implementations.
- Survival, Cox and logistic results recomputed in R from the source file.
- SQL results compared with Python results.
- dbt models compared with the Python package: every derived value, check count and covered metric.
- Headline results compared with the published study.
- Requirements linked to tests ([docs/traceability.md](docs/traceability.md), which also lists the gaps).

## Statistics, models and study design

[reports/statistics.md](reports/statistics.md) covers:

- **R cross-check.** [r/crosscheck.R](r/crosscheck.R) recomputes the Kaplan-Meier, log-rank, Cox and logistic results from the source file, and all 99 compared values agree within the stated tolerances. Its proportional-hazards tests found no evidence of a departure, which is not proof of none.
- **Two logistic models** (symptomatic presentation; death within 9 months in HCC), with bootstrap-corrected discrimination and calibration. They describe this one audit and are **not for clinical use**.
- **Detectable differences** for these group sizes, and a [protocol for a hypothetical reminder trial](docs/experiment_protocol.md) analysed on **simulated data**.

## Quality improvement

[docs/quality_improvement.md](docs/quality_improvement.md) holds a control chart of monthly referrals, with limits from the pre-pandemic year and tested special-cause rules: referrals sat below the centre line for 11 months in a row from March 2020. The limits are provisional and season cannot be separated. The same page has a draft surveillance driver diagram and a **fictional** improvement cycle. No improvement work was carried out.

## Excel workbook

[excel/](excel/README.md) holds a workbook built by `python -m plc.excel`: aggregate study figures with XLOOKUP, a reconciliation of Excel formulas against the Python values, and a PivotTable of made-up records. No patient rows are in it.

## BI tools and cloud

[bi/](bi/README.md) holds the same aggregate figures for Tableau (a packaged workbook), Power BI (a star schema and DAX measures, **untested**) and BigQuery (a dbt project that loads aggregates and made-up claims only). All are keyed on the metric IDs and built by script from the suppressed report files.

## Claims and quality measure simulation

**Simulated, synthetic data, no access to CMS systems.** The study holds no claims, so [claims_sim/](claims_sim/README.md) uses fabricated ones: a simplified claim journey, a ledger reconciliation and a public CMS liver cancer screening measure (MIPS Quality ID 401) in SQL, with test cases and analyst documents. It never reads the study files.

## Demonstration without study data

```bash
python -m plc.synthetic
```

```bash
PLC_DATA_PATH=build/synthetic.csv streamlit run app.py
```

In PowerShell, set `$env:PLC_DATA_PATH="build/synthetic.csv"` first, then run Streamlit. The fabricated records say nothing about patients. No screenshots are included in the repository.

## Optional AI-drafted narrative

`python -m plc.narrative --llm` asks Claude (`claude-opus-5-6`) to word the results. The model is told which values went up or down, **not the values**. It writes sentences with placeholders, and code inserts every number, interval and metric ID. A draft that cites an unknown result, adds a number, contradicts the direction or uses listed causal terms is discarded in favour of a fixed template. Accepted text is labelled as AI-generated and still needs human review: these rules cannot prove the wording is right.

It uses synthetic data unless you add `--allow-real-aggregates`, and the dashboard never calls a model. **The call has been tested only against a local stand-in server, never against the live API.**

```bash
python -m pip install -r requirements-ai.txt
```

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

```bash
python -m plc.narrative --llm
```

API use is billed. This model requires 30-day data retention, so it is not available to organisations on zero data retention without Anthropic's authorisation. The code follows the official documentation for [structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) and [server-side fallback](https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback/server-side-fallback) (a beta feature).

## Privacy

The dashboard, exports and static page show aggregates, hide counts of 1-4 and withhold selections under 20 records. Row-level viewing is off unless `PLC_ALLOW_ROW_LEVEL=1`. The source rows have no direct identifiers but most are unique on a few attributes, and they are in this public repository. The optional dbt build writes a record-level database to `dbt/target/`, which Git ignores. See [docs/privacy.md](docs/privacy.md).

## What has and has not been run

| Item | Status |
|------|--------|
| Tests, lint, data and report builds | Run locally on macOS with Python 3.11 |
| CI workflow | The main, dbt and R jobs passed on GitHub with the control chart (checked 31 December 2026); the BI and cloud files were added after that run |
| R cross-check | Passed locally and in GitHub Actions, in the `rocker/r-ver:4.6.2` container (R 4.6.2, survival 3.8.12) |
| Logistic models | Internally validated only; **not tested on other patients** |
| Reminder trial | **Hypothetical**: not run; its analysis uses simulated data |
| Quality improvement | Control chart computed and tested; driver diagram is a draft and the improvement cycle is **fictional** |
| Claims and measure simulation | Run locally; every record is fabricated and nothing was tested against a CMS system |
| Excel workbook | Opened in Excel 16.118.1 on macOS: 134 reconciliation rows, 0 mismatches; its Power Query script ran only on rows written into it, so file import and refresh are **untested** |
| dbt build and comparison with Python | Run locally on macOS with Python 3.11, dbt-core 1.12.8, DuckDB 2.0.1 |
| Dashboard | Run locally |
| Public deployment | **Not done** |
| Live Claude API call | **Not done** |
| Tableau | The packaged workbook was opened and checked in Tableau Desktop Public Edition 2026.3.3 on macOS; **not published** |
| Power BI | Files and measures written; **untested** |
| BigQuery | The dbt project builds and matches Python on DuckDB; **not yet run in BigQuery** |
| Repository CSV against the published spreadsheet | Matched on 30 December 2026: 450 records, 27 columns, no differing cells |

## Deploying

To use [Streamlit Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app), choose this repository, the branch you want and `app.py`, with Python 3.11. A public app has no login, so decide first whether these aggregates should be public. Leave `PLC_ALLOW_ROW_LEVEL` unset.

## Limitations

One centre, one baseline year, referred patients only, retrospective (pre-pandemic) against prospective (pandemic) data collection, no ethnicity, deprivation, comorbidity or cost data, and small ICC groups. See [bias and limitations](docs/analysis_plan.md#bias-and-limitations).

## Documentation

- [Repository assessment and plan](docs/assessment_and_plan.md)
- [Requirements, cohorts and use cases](docs/requirements.md)
- [Process flow](docs/process_flow.md)
- [Methods, bias and published-value comparison](docs/analysis_plan.md)
- [Statistics, models and study design](reports/statistics.md)
- [Hypothetical trial protocol](docs/experiment_protocol.md)
- [Quality improvement: control chart, driver diagram, improvement cycle](docs/quality_improvement.md)
- [Traceability](docs/traceability.md)
- [Data lineage](docs/lineage.md)
- [Data models](docs/data_model.md)
- [Privacy](docs/privacy.md)
- [Claims and quality measure simulation](claims_sim/README.md)
- [Excel workbook](excel/README.md)
- [BI tools and cloud](bi/README.md)
- [Change request, fictional training example](docs/change_request_training_example.md)

## Data source and licence

Data: Daniel Geh and Helen Reeves, Newcastle University, [doi:10.25405/data.ncl.19590727.v2](https://doi.org/10.25405/data.ncl.19590727.v2), CC BY 4.0. See [DATA_NOTICE.md](DATA_NOTICE.md). The code has no software licence.
