# COVID-19 and newly diagnosed liver cancer

[![CI](https://github.com/Ritik7nehra/Pandemic-impact-on-newly-diagnosed-liver-cancer/actions/workflows/ci.yml/badge.svg)](https://github.com/Ritik7nehra/Pandemic-impact-on-newly-diagnosed-liver-cancer/actions/workflows/ci.yml) [![Security](https://github.com/Ritik7nehra/Pandemic-impact-on-newly-diagnosed-liver-cancer/actions/workflows/security.yml/badge.svg)](https://github.com/Ritik7nehra/Pandemic-impact-on-newly-diagnosed-liver-cancer/actions/workflows/security.yml) ![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white) ![SQL dbt + DuckDB](https://img.shields.io/badge/SQL-dbt%20+%20DuckDB-FF694B?style=flat-square&logo=dbt&logoColor=white) ![R cross-check](https://img.shields.io/badge/R-cross--check-276DC3?style=flat-square&logo=r&logoColor=white) ![Streamlit dashboard](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?style=flat-square&logo=streamlit&logoColor=white) ![Docker container](https://img.shields.io/badge/Docker-container-2496ED?style=flat-square&logo=docker&logoColor=white) [![licence MIT](https://img.shields.io/badge/licence-MIT-green?style=flat-square)](LICENSE)

A clinical outcomes and service-impact analytics project. It asks how referrals, presentation, disease extent, treatment and survival for primary liver cancer differed between the year before the pandemic and its first year, at one UK regional centre (Newcastle-upon-Tyne Hospitals HPB multidisciplinary team, MDT).

It takes a published dataset from question to cohort definition, data checks, analysis and stakeholder reporting. It is descriptive: it does not show that the pandemic caused any change, and it is not for clinical decisions.

**[Live dashboard](https://ritik7nehra-liver-cancer-pandemic-dashboard.static.hf.space/)** · [Results](#results) · [Gallery](#screenshots) · [Tech stack](#technology-stack) · [Skills](#skills-and-evidence) · [How it works](#how-it-fits-together) · [Run it](#quick-start) · [Limits](#limitations)

<a href="https://ritik7nehra-liver-cancer-pandemic-dashboard.static.hf.space/"><img src="docs/assets/dashboard-tour.gif" alt="Animated tour of the interactive dashboard" width="840"></a>

*A tour of the [live dashboard](https://ritik7nehra-liver-cancer-pandemic-dashboard.static.hf.space/). Click it to try it yourself.*

> [!IMPORTANT]
> This is a before-and-after description of one centre's published audit. It does not show that the pandemic caused any change, and it is not for clinical decisions.

## Results

<picture>
  <source media="(max-width: 600px)" srcset="docs/assets/headline-phone.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/headline-dark.svg">
  <img alt="Headline figures before and during the pandemic" src="docs/assets/headline-light.svg" width="780">
</picture>

<!-- generated:findings -->

| Finding | Before → during | Difference (95% CI) | Metric |
|---------|-----------------|---------------------|--------|
| Hepatocellular carcinoma (HCC) referrals | 190 → 120 | rate ratio 0.63 (0.50 to 0.80) | M01 |
| HCC presenting with symptoms | 24% → 40% | +15.8 points (5.2 to 26.3) | M02 |
| HCC mean tumour size | 48.3 mm → 60.0 mm | +11.7 mm (1.4 to 22.0) | M07 |
| HCC median tumour size | 37.0 mm → 44.0 mm | +7.0 mm (-4.0 to 18.0) | M06 |
| Intrahepatic cholangiocarcinoma (ICC) at stage IV | 56% → 83% | +26.8 points (11.5 to 40.2) | M08 |
| HCC alive at 9 months | 63% → 60% | -2.6 points (-13.7 to 8.3) | M17 |
| ICC alive at 9 months | 55% → 34% | -20.9 points (-35.8 to -4.3) | M17 |

<!-- /generated:findings -->

These are exploratory comparisons. After Holm correction for 30 tests, only the fall in referrals (all and HCC), the change in ICC TNM stage distribution and the shorter wait to treatment (all and HCC) stay below 0.05. Treat the rest as leads to check. Full text: [analysis_summary.md](analysis_summary.md).

Of 170 values taken from the [published study](https://doi.org/10.1136/bmjgast-2021-000794), 38 are small counts, or would give one away, and are not repeated here. Of the other 132, 123 are reproduced and 9 differ, 4 of them without a known reason ([details](docs/analysis_plan.md#comparison-with-the-published-study)).

### Referrals fell in every quarter

<picture>
  <source media="(max-width: 600px)" srcset="docs/assets/referrals-phone.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/referrals-dark.svg">
  <img alt="New referrals per quarter, before and during the pandemic" src="docs/assets/referrals-light.svg" width="780">
</picture>

### More patients arrived with symptoms

<picture>
  <source media="(max-width: 600px)" srcset="docs/assets/presentation-phone.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/presentation-dark.svg">
  <img alt="How patients with HCC came to attention" src="docs/assets/presentation-light.svg" width="780">
</picture>

### Survival

<picture>
  <source media="(max-width: 600px)" srcset="docs/assets/survival-phone.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/survival-dark.svg">
  <img alt="Kaplan-Meier survival for HCC and ICC" src="docs/assets/survival-light.svg" width="780">
</picture>

The pandemic group had less follow-up, so its curves are shorter.

<details>
<summary><b>Every metric, by cancer type</b></summary>
<br>

<!-- generated:metrics -->

| ID | Measure | Group | Before | During | Change (95% CI) |
|----|---------|-------|--------|--------|-----------------|
| M01 | Referrals | All PLC | 266 | 184 | rate ratio 0.69 (0.57 to 0.84) |
| M01 | Referrals | HCC | 190 | 120 | rate ratio 0.63 (0.50 to 0.80) |
| M01 | Referrals | ICC | 76 | 64 | rate ratio 0.84 (0.59 to 1.19) |
| M02 | Symptomatic presentation | All PLC | 39% | 53% | +14.5 points (5.2 to 23.6) |
| M02 | Symptomatic presentation | HCC | 24% | 40% | +15.8 points (5.2 to 26.3) |
| M02 | Symptomatic presentation | ICC | 75% | 78% | +3.1 points (-11.1 to 16.8) |
| M03 | Surveillance presentation | All PLC | 27% | hidden | hidden (small counts) |
| M03 | Surveillance presentation | HCC | 34% | 27% | -7.0 points (-17.0 to 3.6) |
| M03 | Surveillance presentation | ICC | 9% | hidden | hidden (small counts) |
| M04 | Incidental presentation | All PLC | 35% | hidden | hidden (small counts) |
| M04 | Incidental presentation | HCC | 42% | 33% | -8.8 points (-19.3 to 2.4) |
| M04 | Incidental presentation | ICC | 16% | hidden | hidden (small counts) |
| M05 | Presentation route distribution | All PLC | - | - | Cramer's V 0.15 |
| M05 | Presentation route distribution | HCC | - | - | Cramer's V 0.17 |
| M05 | Presentation route distribution | ICC | - | - | Cramer's V 0.17 |
| M06 | Median tumour size | All PLC | 40.0 mm | 44.0 mm | +4.0 mm (-3.5 to 15.0) |
| M06 | Median tumour size | HCC | 37.0 mm | 44.0 mm | +7.0 mm (-4.0 to 18.0) |
| M06 | Median tumour size | ICC | 50.0 mm | 42.0 mm | -8.0 mm (-20.5 to 17.0) |
| M07 | Mean tumour size | All PLC | 50.4 mm | 57.6 mm | +7.2 mm (-1.1 to 15.5) |
| M07 | Mean tumour size | HCC | 48.3 mm | 60.0 mm | +11.7 mm (1.4 to 22.0) |
| M07 | Mean tumour size | ICC | 57.5 mm | 51.3 mm | -6.2 mm (-20.4 to 8.1) |
| M08 | Advanced stage | HCC | 68% | 73% | +4.9 points (-5.6 to 14.8) |
| M08 | Advanced stage | ICC | 56% | 83% | +26.8 points (11.5 to 40.2) |
| M09 | TNM stage distribution | HCC | - | - | Cramer's V 0.09 |
| M09 | TNM stage distribution | ICC | - | - | Cramer's V 0.33 |
| M10 | BCLC stage distribution | HCC | - | - | Cramer's V 0.08 |
| M11 | Spontaneous haemorrhage | HCC | hidden | 4% | hidden (small counts) |
| M12 | Curative-intent first treatment | All PLC | 17% | 18% | +0.7 points (-6.3 to 8.0) |
| M12 | Curative-intent first treatment | HCC | 15% | 18% | +3.1 points (-5.2 to 12.1) |
| M12 | Curative-intent first treatment | ICC | 21% | 16% | -4.9 points (-17.6 to 8.5) |
| M13 | Supportive care only | All PLC | 51% | 55% | +3.8 points (-5.6 to 13.1) |
| M13 | Supportive care only | HCC | 52% | 53% | +1.2 points (-10.1 to 12.4) |
| M13 | Supportive care only | ICC | 49% | 58% | +9.4 points (-7.2 to 25.2) |
| M14 | Median wait to first treatment | All PLC | 2.2 months | 1.5 months | -0.7 months (-1.1 to -0.1) |
| M14 | Median wait to first treatment | HCC | 2.4 months | 1.6 months | -0.8 months (-1.3 to -0.2) |
| M14 | Median wait to first treatment | ICC | 1.7 months | 1.4 months | -0.3 months (-1.1 to 0.3) |
| M15 | Consistent surveillance | HCC | 78% | 48% | -30.2 points (-46.5 to -11.9) |
| M16 | 6-month survival | All PLC | 67% | 61% | -5.9 points (-14.9 to 3.0) |
| M16 | 6-month survival | HCC | 70% | 72% | +1.7 points (-8.9 to 11.7) |
| M16 | 6-month survival | ICC | 61% | 42% | -18.3 points (-33.6 to -1.7) |
| M17 | 9-month survival | All PLC | 61% | 51% | -9.4 points (-18.6 to -0.1) |
| M17 | 9-month survival | HCC | 63% | 60% | -2.6 points (-13.7 to 8.3) |
| M17 | 9-month survival | ICC | 55% | 34% | -20.9 points (-35.8 to -4.3) |
| M18 | Median survival | All PLC | 15.5 months | 9.6 months | -6.0 months |
| M18 | Median survival | HCC | 19.1 months | 17.5 months | -1.6 months |
| M18 | Median survival | ICC | 11.4 months | 4.7 months | -6.7 months |
| M19 | Mean survival within 9 months | All PLC | 6.8 months | 6.3 months | -0.5 months (-1.1 to 0.1) |
| M19 | Mean survival within 9 months | HCC | 7.0 months | 7.0 months | +0.0 months (-0.6 to 0.7) |
| M19 | Mean survival within 9 months | ICC | 6.4 months | 4.9 months | -1.5 months (-2.6 to -0.3) |
| M20 | Survival curves compared | All PLC | - | - | +0.1 p-value |
| M20 | Survival curves compared | HCC | - | - | +1.0 p-value |
| M20 | Survival curves compared | ICC | - | - | +0.0 p-value |
| M21 | Adjusted hazard ratio | All PLC | - | - | hazard ratio 1.20 (0.93 to 1.56) |
| M21 | Adjusted hazard ratio | HCC | - | - | hazard ratio 0.99 (0.71 to 1.39) |
| M21 | Adjusted hazard ratio | ICC | - | - | hazard ratio 1.57 (1.04 to 2.37) |
| M22 | Adjusted hazard ratio, 9-month follow-up | All PLC | - | - | hazard ratio 1.30 (0.98 to 1.73) |
| M22 | Adjusted hazard ratio, 9-month follow-up | HCC | - | - | hazard ratio 1.06 (0.73 to 1.53) |
| M22 | Adjusted hazard ratio, 9-month follow-up | ICC | - | - | hazard ratio 1.69 (1.07 to 2.67) |
| M23 | Median age | All PLC | 72.0 years | 72.0 years | +0.0 years (-2.0 to 2.0) |
| M23 | Median age | HCC | 72.0 years | 71.5 years | -0.5 years (-3.0 to 3.0) |
| M23 | Median age | ICC | 71.0 years | 72.0 years | +1.0 years (-2.0 to 4.0) |
| M24 | Performance status 0-1 | All PLC | 66% | 62% | -3.4 points (-12.4 to 5.6) |
| M24 | Performance status 0-1 | HCC | 66% | 59% | -6.8 points (-17.8 to 4.2) |
| M24 | Performance status 0-1 | ICC | 66% | 69% | +3.0 points (-12.6 to 18.0) |
| M25 | Male | All PLC | 72% | 78% | +5.5 points (-2.7 to 13.4) |
| M25 | Male | HCC | 77% | 84% | +7.3 points (-2.0 to 15.8) |
| M25 | Male | ICC | 61% | 66% | +5.1 points (-10.8 to 20.4) |
| M26 | Cirrhosis | HCC | 71% | 67% | -3.9 points (-14.6 to 6.5) |

<!-- /generated:metrics -->

`hidden` means a count of 1-4, or a figure that would give one away. `-` means the metric has no before and after value.

</details>

<details>
<summary><b>Statistics, R cross-check and models</b></summary>
<br>

[reports/statistics.md](reports/statistics.md) covers:

- **R cross-check.** [r/crosscheck.R](r/crosscheck.R) recomputes the Kaplan-Meier, log-rank, Cox and logistic results from the source file, and all 99 compared values agree within the stated tolerances. Its proportional-hazards tests found no evidence of a departure, which is not proof of none.
- **Two logistic models** (symptomatic presentation; death within 9 months in HCC), with bootstrap-corrected discrimination and calibration. They describe this one audit and are **not for clinical use**.
- **Detectable differences** for these group sizes, and a [protocol for a hypothetical reminder trial](docs/experiment_protocol.md) analysed on **simulated data**.

</details>

<details>
<summary><b>Quality improvement: control chart</b></summary>
<br>

[docs/quality_improvement.md](docs/quality_improvement.md) holds a control chart of monthly referrals, with limits from the pre-pandemic year and tested special-cause rules: referrals sat below the centre line for 11 months in a row from March 2020. The limits are provisional and season cannot be separated. The same page has a draft surveillance driver diagram and a **fictional** improvement cycle. No improvement work was carried out.

</details>

<details>
<summary><b>Claims and quality measure simulation (made-up records)</b></summary>
<br>

**Simulated, synthetic data, no access to CMS systems.** The study holds no claims, so [claims_sim/](claims_sim/README.md) uses fabricated ones: a simplified claim journey, a ledger reconciliation and a public CMS liver cancer screening measure (MIPS Quality ID 401) in SQL, with test cases and analyst documents. It never reads the study files.

</details>

<details>
<summary><b>Excel, Tableau, Power BI and BigQuery</b></summary>
<br>

[excel/](excel/README.md) holds a workbook built by `python -m plc.excel`: aggregate study figures with XLOOKUP, a reconciliation of Excel formulas against the Python values, and a PivotTable of made-up records. No patient rows are in it.

[bi/](bi/README.md) holds the same aggregate figures for Tableau (a packaged workbook), Power BI (a star schema and DAX measures, **untested**) and BigQuery (a dbt project that loads aggregates and made-up claims only). All are keyed on the metric IDs and built by script from the suppressed report files.

</details>

<details>
<summary><b>AI-drafted narrative with checks against invented figures</b></summary>
<br>

`python -m plc.narrative --llm` asks Claude (`claude-opus-5-6`) to word the results. The model is told which values went up or down, **not the values**. It writes sentences with placeholders, and code inserts every number, interval and metric ID. A draft that cites an unknown result, adds a number, contradicts the direction or uses listed causal terms is discarded in favour of a fixed template. Accepted text is labelled as AI-generated and still needs human review: these rules cannot prove the wording is right.

It uses synthetic data unless you add `--allow-real-aggregates`, and the dashboard never calls a model. **The call has only worked against a local stand-in server.** One live attempt on 31 December 2026 was rejected before the model ran, because the account had no API credit.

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

</details>

<details>
<summary><b>How results are checked</b></summary>
<br>

- Schema, range, duplicate and consistency checks before analysis, and source-to-derived reconciliation after ([reports/data_quality.md](reports/data_quality.md)).
- Statistics compared with textbook values and independent implementations.
- Survival, Cox and logistic results recomputed in R from the source file.
- SQL results compared with Python results.
- dbt models compared with the Python package: every derived value, check count and covered metric.
- Headline results compared with the published study.
- Requirements linked to tests ([docs/traceability.md](docs/traceability.md), which also lists the gaps).

</details>

## Screenshots

<details>
<summary><b>Streamlit dashboard, six tabs</b></summary>
<br>

| Overview | Pandemic impact |
|----------|-----------------|
| [![Overview tab](docs/screenshots/overview.png)](docs/screenshots/overview.png) | [![Pandemic impact tab](docs/screenshots/pandemic-impact.png)](docs/screenshots/pandemic-impact.png) |

Also: [clinical profile](docs/screenshots/clinical-profile.png), [treatment and survival](docs/screenshots/treatment-and-survival.png), [surveillance](docs/screenshots/surveillance.png) and [quality improvement](docs/screenshots/quality-improvement.png). Taken on 31 December 2026 from the dashboard run locally. The data quality tab is left out, because its table shows how many records each check flags, which can be 2 or 4.

</details>

## The interactive page

[`static_dashboard.html`](static_dashboard.html) is one self-contained file: no server, no network, no library downloads. Open it in a browser to:

- switch between all referrals, HCC and ICC, and show or hide either period;
- move between findings, diagnosis, treatment and survival, surveillance, patients, every metric and the method;
- hover or use the keyboard for exact values, play the survival curves month by month, search and sort the metrics, and download them as CSV;
- use a dark or light theme, on a phone or a desktop.

It receives only suppressed aggregates, including for views that are not on screen. A [test](tests/test_dashboard.py) solves everything it publishes together and fails if any count of 1-4 can be recovered. It is built by `plc/page.py` and `plc/web/`.

## Technology stack

| Layer | Tools |
|-------|-------|
| Analyse | Python, pandas, NumPy, SciPy, statsmodels, R, SQL, Excel |
| Model and move | dbt, DuckDB, SQLite, star schema, BigQuery (untested) |
| Show | Streamlit, Plotly, HTML/CSS/JavaScript, SVG, Tableau, Power BI (untested) |
| Ship | Git, GitHub Actions, Docker, Hugging Face Spaces, CodeQL, pip-audit, Dependabot, pytest, Ruff |

## Skills and evidence

**Verified:** run, and checked by tests or by hand. **Simulated:** works on made-up records or a hypothetical design, so nothing real was tested. **Untested:** written, but not run in the tool or service it is meant for.

### Data analysis and programming

<details>
<summary><b>8 skills, each linked to its evidence</b></summary>
<br>

| Skill | Evidence | Status |
|-------|----------|--------|
| Advanced SQL: joins, aggregation, common table expressions, window functions | [queries](sql/queries.sql), [tests](tests/test_sql.py) | Verified |
| Python, pandas, NumPy | [metrics](plc/metrics.py), [tests](tests/test_study_data.py) | Verified |
| R | [cross-check script](r/crosscheck.R), [its results](reports/r_crosscheck.csv) | Verified |
| Excel: lookups, PivotTable, reconciliation | [workbook](excel/liver_outcomes.xlsx), [what was checked](excel/README.md) | Verified |
| Excel: Power Query file import and refresh | [query](excel/power_query.pq), [what was checked](excel/README.md) | Untested |
| Data profiling, cleaning and reproducible analysis | [checks](plc/quality.py), [build](prepare_data.py) | Verified |
| Cohorts, confidence intervals, survival, regression with internal validation | [statistics report](reports/statistics.md), [models](plc/models.py) | Verified |
| Experiment design, sample size, power, A/B analysis | [hypothetical protocol](docs/experiment_protocol.md), [power](plc/power.py) | Simulated |

</details>

### Healthcare analytics

<details>
<summary><b>8 skills, each linked to its evidence</b></summary>
<br>

| Skill | Evidence | Status |
|-------|----------|--------|
| Clinical outcomes: presentation, stage, treatment, survival | [summary](analysis_summary.md), [statistics](plc/stats.py) | Verified |
| Quality improvement: control chart | [control chart](plc/spc.py), [tests](tests/test_spc.py) | Verified |
| Quality improvement: driver diagram and fictional improvement cycle | [document](docs/quality_improvement.md) | Simulated |
| Claims analysis and claim processing steps | [claim journey](claims_sim/journey.py), [notes](claims_sim/README.md) | Simulated |
| Quality measure: CMS MIPS 401 (not HEDIS or STAR) | [measure SQL](claims_sim/measure.sql), [results](claims_sim/report.md) | Simulated |
| Healthcare definitions and source-to-metric mapping | [lineage](docs/lineage.md), [data dictionary](data_dictionary.csv) | Verified |
| Privacy, governance and small-count controls | [privacy](docs/privacy.md), [suppression](plc/privacy.py), [tests](tests/test_metrics_privacy.py) | Verified |
| Missingness, bias, follow-up differences, uncertainty | [methods](docs/analysis_plan.md), [data quality](reports/data_quality.md) | Verified |

</details>

### Business analysis

<details>
<summary><b>2 skills, each linked to its evidence</b></summary>
<br>

| Skill | Evidence | Status |
|-------|----------|--------|
| Requirements, use cases, process flow, traceability | [requirements](docs/requirements.md), [process](docs/process_flow.md), [traceability](docs/traceability.md) | Verified |
| Interface mapping, change request, acceptance test cases (fictional) | [mapping](claims_sim/docs/interface_mapping.md), [change request](claims_sim/docs/change_request.md), [test cases](claims_sim/docs/uat_test_cases.md) | Simulated |

</details>

### Data engineering and BI

<details>
<summary><b>13 skills, each linked to its evidence</b></summary>
<br>

| Skill | Evidence | Status |
|-------|----------|--------|
| Relational and analytical data model | [schema](sql/schema.sql), [data models](docs/data_model.md) | Verified |
| ELT with dbt, data tests, reconciliation | [dbt project](dbt/dbt_project.yml), [tests](tests/test_dbt.py) | Verified |
| Cloud warehouse: BigQuery | [dbt project](bi/bigquery/dbt_project.yml), [notes](bi/bigquery/README.md) | Untested |
| Streamlit dashboard | [app](app.py), [tests](tests/test_app.py) | Verified |
| Interactive web page without a server (HTML, CSS, JavaScript, SVG charts) | [page](static_dashboard.html), [script](plc/web/page.js), [data](plc/page.py), [tests](tests/test_dashboard.py) | Verified |
| Tableau | [workbook](bi/tableau/liver_outcomes.twbx), [what was checked](bi/README.md) | Verified |
| Power BI | [DAX measures](bi/powerbi/measures.dax), [notes](bi/powerbi/README.md) | Untested |
| KPI definitions and dashboard-ready tables | [definitions](docs/requirements.md), [BI tables](reports/bi/fact_metric.csv) | Verified |
| Reproducible tests and Git CI | [workflow](.github/workflows/ci.yml) | Verified |
| Container for the dashboard: Docker | [Dockerfile](Dockerfile), [CI job](.github/workflows/ci.yml) | Verified |
| Result charts and tables generated from the data, checked for drift | [generator](plc/showcase.py), [tests](tests/test_showcase.py) | Verified |
| DevSecOps: code scanning and dependency audit | [security workflow](.github/workflows/security.yml) | Verified |
| Automated dependency updates: Dependabot | [configuration](.github/dependabot.yml) | Verified |
| Test coverage report in CI | [workflow](.github/workflows/ci.yml) | Verified |

</details>

### AI and automation

<details>
<summary><b>2 skills, each linked to its evidence</b></summary>
<br>

| Skill | Evidence | Status |
|-------|----------|--------|
| AI-worded summary of aggregate results, against the live API | [code](plc/narrative.py) | Untested |
| Checks that stop an AI draft inventing figures | [code](plc/narrative.py), [tests](tests/test_narrative.py) | Verified |

</details>

### Not demonstrated

| What | What it would take |
|------|--------------------|
| MCS, BISS, CWF, HIGLAS, PECOS, Facets, SAP, Palantir | Employer or contractor access to the real system. The claims simulation imitates the jobs a few of them do; that is not experience with them |
| Real Medicare claims | An approved data use agreement |
| HEDIS or STAR compliance | An NCQA licence, certified measure logic and health plan data |
| Causal effect of the pandemic | A comparison group the pandemic did not affect |
| A/B testing on real users | A real intervention with random assignment |
| Machine learning beyond logistic regression | Far more than 450 records |
| Airflow | A recurring data feed; this is one fixed file |

Savings and HIPAA certification are not claimed.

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

```mermaid
flowchart LR
    P[Push or pull request] --> L[Lint] --> D[Reports match the data] --> T[Tests and coverage]
    P --> R[R recomputes the statistics]
    P --> B[dbt build and comparison]
    P --> C[Docker build and smoke test]
    P --> S[CodeQL and dependency audit]
```

<details>
<summary><b>What is in each folder</b></summary>
<br>

| Path | Contents |
|------|----------|
| `plc/` | Pipeline, checks, statistics, metrics, suppression, charts, narrative |
| `app.py` | Streamlit dashboard |
| `prepare_data.py`, `run_analysis.py`, `generate_static_dashboard.py` | Command-line builds |
| `plc/web/` | HTML, CSS and JavaScript of the interactive page |
| `sql/` | Star schema, metric queries and analysis queries |
| `dbt/` | Optional dbt models and data tests on DuckDB |
| `r/` | R script that recomputes the survival and regression results |
| `reports/` | Generated data-quality, statistics and published-value reports, R results, BI CSVs |
| `reference/published_values.csv` | Figures transcribed from the study, with small counts hidden |
| `tests/` | Automated tests |
| `docs/` | Requirements, methods, traceability, privacy, data model |

</details>

## Quick start

### With Python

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

### With Docker

```bash
docker build -t liver-dashboard .
```

```bash
docker run --rm -p 8501:8501 liver-dashboard
```

Then open <http://localhost:8501>. The image holds code only, so this runs on made-up records and the page says so. The [Dockerfile](Dockerfile) shows how to mount the study files read-only instead; that variant has not been run.

<details>
<summary><b>Demonstration without study data</b></summary>
<br>

```bash
python -m plc.synthetic
```

```bash
PLC_DATA_PATH=build/synthetic.csv streamlit run app.py
```

In PowerShell, set `$env:PLC_DATA_PATH="build/synthetic.csv"` first, then run Streamlit. The fabricated records say nothing about patients.

</details>

<details>
<summary><b>All commands</b></summary>
<br>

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
| Rebuild the README charts and tables | `python -m plc.showcase` |

</details>

## Study definitions

<details>
<summary><b>Cohorts</b></summary>
<br>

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

</details>

<details>
<summary><b>Data dictionary</b></summary>
<br>

[data_dictionary.csv](data_dictionary.csv) lists all 46 columns of the prepared data: source or derived, type, expected values, origin and description. [docs/lineage.md](docs/lineage.md) traces source fields to metrics and dashboard tabs.

</details>

<details>
<summary><b>Example questions and where to answer them</b></summary>
<br>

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

</details>

## Privacy

The dashboard, exports and static page show aggregates, hide counts of 1-4 and withhold selections under 20 records. Row-level viewing is off unless `PLC_ALLOW_ROW_LEVEL=1`. The source rows have no direct identifiers but most are unique on a few attributes, and they are in this public repository. The optional dbt build writes a record-level database to `dbt/target/`, which Git ignores. See [docs/privacy.md](docs/privacy.md).

## What has and has not been run

| Item | Status |
|------|--------|
| Tests, lint, data and report builds | Run locally on macOS with Python 3.11 |
| CI workflow | The test, dbt, R and Docker jobs passed on [pull request 10](https://github.com/Ritik7nehra/Pandemic-impact-on-newly-diagnosed-liver-cancer/pull/10) |
| Docker image | Built in CI, which checks that it holds no data file, renders the app on made-up records and gets an answer from the server. Not run on a local machine |
| Code scanning and dependency audit | Passed in CI. The audit covers every requirements file, with one advisory set aside: CVE-2026-137940 in Pillow has no fixed release and the function it affects is not used |
| Test coverage | Reported on each CI run's summary page |
| R cross-check | Passed locally and in GitHub Actions, in the `rocker/r-ver:4.6.2` container (R 4.6.2, survival 3.8.12) |
| Logistic models | Internally validated only; **not tested on other patients** |
| Reminder trial | **Hypothetical**: not run; its analysis uses simulated data |
| Quality improvement | Control chart computed and tested; driver diagram is a draft and the improvement cycle is **fictional** |
| Claims and measure simulation | Run locally; every record is fabricated and nothing was tested against a CMS system |
| Excel workbook | Opened in Excel 16.118.1 on macOS: 134 reconciliation rows, 0 mismatches; its Power Query script ran only on rows written into it, so file import and refresh are **untested** |
| dbt build and comparison with Python | Run locally on macOS with Python 3.11, dbt-core 1.12.8, DuckDB 2.0.1 |
| Dashboard | Run locally; screenshots taken 31 December 2026 |
| Interactive static page | Built, tested and checked in a browser locally on 31 December 2026, at desktop and phone widths |
| Public deployment | The static page is [on Hugging Face](https://huggingface.co/spaces/Ritik7nehra/liver-cancer-pandemic-dashboard). The interactive version was checked there on 31 December 2026. The Streamlit dashboard is **not deployed** |
| Live Claude API call | **Not done**: one attempt on 31 December 2026 was rejected for lack of API credit |
| Tableau | The packaged workbook was opened and checked in Tableau Desktop Public Edition 2026.3.3 on macOS; **not published** |
| Power BI | Files and measures written; **untested** |
| BigQuery | The dbt project builds and matches Python on DuckDB; **not yet run in BigQuery** |
| Repository CSV against the published spreadsheet | Matched on 30 December 2026: 450 records, 27 columns, no differing cells |

## Deploying

[`static_dashboard.html`](static_dashboard.html) is hosted as a free [Hugging Face static Space](https://huggingface.co/spaces/Ritik7nehra/liver-cancer-pandemic-dashboard). The Space holds a short page that loads the file from this repository at one fixed commit, so update that commit ID there after rebuilding the file.

The Streamlit dashboard is not deployed. On Hugging Face it would need a Docker Space, which required a paid plan on 31 December 2026. To use [Streamlit Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app), choose this repository, the branch you want and `app.py`, with Python 3.11. A public app has no login, so decide first whether these aggregates should be public. Leave `PLC_ALLOW_ROW_LEVEL` unset.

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

Data: Daniel Geh and Helen Reeves, Newcastle University, [doi:10.25405/data.ncl.19590727.v2](https://doi.org/10.25405/data.ncl.19590727.v2), CC BY 4.0. See [DATA_NOTICE.md](DATA_NOTICE.md). The data is not covered by the code's licence.

The code is under the [MIT licence](LICENSE).
