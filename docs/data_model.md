# Data models

## Local SQL star schema

`python -m plc.mart --run-queries` builds `build/plc.db` (SQLite) from the source file and runs [`sql/queries.sql`](../sql/queries.sql). The fact table is row-level, so the file is not committed.

```mermaid
erDiagram
    dim_cohort ||--o{ fact_referral : cohort_key
    dim_cancer_type ||--o{ fact_referral : cancer_key
    dim_presentation ||--o{ fact_referral : presentation_key
    dim_treatment |o--o{ fact_referral : treatment_key
    fact_referral {
        int referral_key "surrogate row number"
        int window_month
        text age_group
        real tumour_size_mm
        real survival_months
        int died
    }
```

`tests/test_sql.py` checks that each metric query returns the same numbers as the Python metrics. The three analysis queries (`a01` to `a03`) add running totals, ranking and period comparison, and hide counts under 5.

## dbt models on DuckDB

An optional second route from the source file to a star schema and metric values, written in SQL. Install it in its own environment:

```bash
python -m venv .venv-dbt && source .venv-dbt/bin/activate
pip install -r requirements-dev.txt -r requirements-dbt.txt
cd dbt && dbt build
```

```mermaid
flowchart LR
    source_csv["covid-liver.csv"] --> raw_referrals
    codebook_csv["reference/codebook.csv"] --> stg_codebook
    raw_referrals --> stg_referrals
    stg_referrals --> int_referrals
    stg_codebook --> int_referrals
    int_referrals --> dim_cancer_type
    int_referrals --> dim_presentation
    int_referrals --> dim_treatment
    int_referrals --> fct_referral
    dim_cohort --> fct_referral
    dim_cancer_type --> fct_referral
    dim_presentation --> fct_referral
    dim_treatment --> fct_referral
    fct_referral --> population_referral
    dim_cancer_type --> population_referral
    dim_presentation --> population_referral
    dim_treatment --> population_referral
    population_referral --> survival_curve
    dim_cohort --> mart_metrics
    population_referral --> mart_metrics
    survival_curve --> mart_metrics
```

| Layer | Models | What happens |
|-------|--------|--------------|
| Staging | `raw_referrals`, `stg_codebook`, `stg_referrals` | A Python model decodes the Windows-1252 file; SQL trims, types and labels blanks |
| Intermediate | `int_referrals` | The derived fields in `data_dictionary.csv` |
| Marts | `dim_*`, `fct_referral`, `population_referral`, `survival_curve`, `mart_metrics` | Star schema, Kaplan-Meier in SQL, cohort values by metric ID |

`dbt build` also runs the data checks DQ01 to DQ13 and RC01 to RC05 as dbt tests, under the same IDs. A failed error check stops the models after it.

`mart_metrics` covers M01 to M04, M06 to M08, M11 to M19 and M23 to M26: counts, rates, medians, means and survival estimates. Confidence intervals, p-values, effect sizes, the log-rank test and Cox models are calculated only in Python.

`tests/test_dbt.py` compares dbt with Python on the study file and on altered synthetic records: every derived value row by row, every check count, and every covered metric value (to 1e-9).

**`dbt/target/plc.duckdb` holds record-level data and unsuppressed values.** Git ignores it. Do not share it or load it into a shared warehouse.

`dbt docs generate` followed by `dbt docs serve`, both run in `dbt/`, shows the same lineage with model descriptions.

## Aggregate model for BI tools

`python run_analysis.py` writes three CSV files to `reports/bi/`. They contain aggregates only, with small cells suppressed.

| File | Grain | Key |
|------|-------|-----|
| `fact_metric.csv` | One value per metric, population and cohort (or `Change`) | `metric_id`, `population`, `cohort` |
| `dim_metric.csv` | One row per metric | `metric_id` |
| `dim_cohort.csv` | One row per cohort | `cohort` |

Keep `Change` rows out of charts that compare the two windows, and never sum `value` across metrics: the units differ.

`python -m plc.bi` turns these into a star schema in `bi/data/`, which the Power BI notes and the BigQuery project both use. `Change` rows get their own fact, so comparisons of different kinds are not mixed with cohort values.

| Table | Grain | Key |
|-------|-------|-----|
| `fact_value` | One value per metric, population and cohort | `metric_id`, `population`, `cohort` |
| `fact_change` | One comparison per metric and population | `metric_id`, `population` |
| `dim_metric` | One row per metric | `metric_id` |
| `dim_population` | All primary liver cancer, HCC, ICC | `population` |
| `dim_cohort` | One row per cohort | `cohort` |

Tableau uses one wide table of the cohort values, `bi/tableau/metrics.csv`. See [bi/README.md](../bi/README.md) for what has been run.
