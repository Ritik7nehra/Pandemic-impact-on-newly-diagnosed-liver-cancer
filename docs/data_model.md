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

`tests/test_sql.py` checks that each query returns the same numbers as the Python metrics.

## Aggregate model for BI tools

`python run_analysis.py` writes three CSV files to `reports/bi/`. They contain aggregates only, with small cells suppressed.

| File | Grain | Key |
|------|-------|-----|
| `fact_metric.csv` | One value per metric, population and cohort (or `Change`) | `metric_id`, `population`, `cohort` |
| `dim_metric.csv` | One row per metric | `metric_id` |
| `dim_cohort.csv` | One row per cohort | `cohort` |

In Power BI or Tableau, relate `fact_metric` to each dimension on its key. Keep `Change` rows out of charts that compare the two windows, and never sum `value` across metrics: the units differ.

**No Power BI or Tableau file is included, and neither tool has been used to open these CSVs.**
