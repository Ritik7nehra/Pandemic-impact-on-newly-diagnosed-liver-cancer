# Power BI model (untested)

**Status: untested.** Power BI Desktop runs on Windows only and the web service does not accept personal email sign-ups, so neither has loaded these files or run a measure. The automated tests check only that each table, column, measure and metric ID named here exists.

## Load

In Power BI Desktop, use **Get data > Text/CSV** for the five files in [`../data`](../data): `fact_value`, `fact_change`, `dim_metric`, `dim_population` and `dim_cohort`. Keep the file names as table names. Load `value`, `ci_low`, `ci_high`, `numerator`, `denominator`, `p_value` and `p_holm` as decimal numbers, and `hidden` as true or false.

## Relate

Each relationship is many-to-one with a single filter direction, from the dimension to the fact.

| From | To |
|---|---|
| `fact_value[metric_id]` | `dim_metric[metric_id]` |
| `fact_value[population]` | `dim_population[population]` |
| `fact_value[cohort]` | `dim_cohort[cohort]` |
| `fact_change[metric_id]` | `dim_metric[metric_id]` |
| `fact_change[population]` | `dim_population[population]` |

Set `dim_cohort[cohort]` and `dim_population[population]` to **Sort by column** `sort_order`.

## Measures

Add each block of [`measures.dax`](measures.dax) as a new measure. `Metric value` is blank unless one metric, population and period are selected, so figures with different units are never added together.

## Check

A matrix with metrics on rows, periods on columns and `Value label` as the value should show these figures for all primary liver cancer:

| Metric | Population | Pre-pandemic | Pandemic |
|---|---|---|---|
| M01 | All PLC | 266 | 184 |
| M02 | All PLC | 38.7% | 53.3% |
| M13 | All PLC | 51.1% | 54.9% |

`fact_change` holds different kinds of comparison (a rate ratio, a difference in points and so on). Show `Change meaning` next to `Change`.

## Privacy

These files are the published study in aggregate, with counts from 1 to 4 hidden. Do not add the record-level study file to the model, and do not use **Publish to web**.
