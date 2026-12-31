# Cloud build in BigQuery

**Status: never run in BigQuery.** It builds and passes its tests on DuckDB, and dbt loads it with the BigQuery adapter, but no BigQuery job has run, so differences between the two SQL dialects may remain.

A small dbt project, separate from [`../../dbt`](../../dbt), that loads only:

- the aggregate star schema in [`../data`](../data), with counts from 1 to 4 already hidden
- **made-up** claim records written by `python -m plc.bi`

It has no path to the study file, so record-level study data cannot be loaded from here.

It builds a reporting view of the measures and rewrites the simulated screening measure in SQL that runs on both DuckDB and BigQuery. Two tests require every patient result and both rates to equal the ones Python gets, so a successful build is also the comparison.

## Run it locally, with no account

```bash
python -m venv .venv-dbt && . .venv-dbt/bin/activate
pip install -r requirements-bigquery.txt
python -m plc.bi
cd bi/bigquery && dbt build --profiles-dir .
```

## Run it in the BigQuery sandbox

The sandbox needs a Google account and no billing account. Its tables expire after 60 days.

1. Open [the BigQuery console](https://console.cloud.google.com/bigquery) and create a project.
2. Sign in from your own terminal: `gcloud auth application-default login`.
3. From `bi/bigquery`:

```bash
PLC_BQ_PROJECT=your-project-id dbt build --target bigquery --profiles-dir .
```

4. When you have finished: `gcloud auth application-default revoke`.
