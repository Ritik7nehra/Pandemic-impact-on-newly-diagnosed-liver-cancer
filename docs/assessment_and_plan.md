# Repository assessment and implementation plan

Assessed on 2026-12-30 against commit `2e80dca`. Findings marked **verified** were reproduced by running code or checking a primary source.

## What already works well

- A clear question with two equal 12-month windows.
- `prepare_data.py` validates required columns, handles the Windows-1252 encoding and leaves missing values missing.
- Unusual treatment intervals are flagged, not deleted.
- The README and summary already say the comparison is descriptive, not causal.
- The dashboard has a sensible tab structure and a theme.

## Defects in the original version (all verified)

| ID | Severity | Finding | Effect |
|----|----------|---------|--------|
| D1 | Critical | The default `Etiology` filter removes records with no etiology. | The dashboard showed **311 of 450** patients and **0 ICC cases** on first load. Its headline read "191 to 120 (-37.2%)" instead of 266 to 184 (-30.8%). |
| D2 | Critical | Median survival was the median of follow-up time, including patients still alive. | Pandemic-period patients had less follow-up by design. For HCC this showed 19.7 vs 10.5 months; Kaplan-Meier medians are 19.1 vs 17.5 (log-rank p = 0.96). |
| D3 | High | `Month` is the month of the study window (1 = March) but was labelled as a calendar month (1 = January). | Every monthly chart label was two months out. |
| D4 | Medium | Cancer type was inferred from staging fields. | Two ICC patients were labelled `Review` (ICC 74 vs the published 76). The `Cancer` flag reproduces the published counts. |
| D5 | Medium | The alive/dead share was compared between cohorts with different follow-up. | Same bias as D2. |
| D6 | Medium | The notebook reads `../data/covid_liver_clean.csv`, which does not exist. | The notebook could not run. |
| D7 | Low | No tests, CI or pinned dependencies; `scikit-learn` is listed but unused, and `nbformat` is needed only to show charts in the notebook. | Results could drift unnoticed. |

## Privacy and data governance

**Source (verified).** The study is Geh et al., *BMJ Open Gastroenterology* 2022, [doi:10.1136/bmjgast-2021-000794](https://doi.org/10.1136/bmjgast-2021-000794). The authors published its dataset on the Newcastle University repository under **CC BY 4.0**, [doi:10.25405/data.ncl.19590727](https://doi.org/10.25405/data.ncl.19590727.v2). The repository's record counts match the paper.

**Verified later (30 December 2026).** The repository CSV matches the published `.xlsx` cell for cell (`python -m plc.source`). The same comparison showed that `Prev_known_cirrhosis` is marked yes for every ICC record in the source (check DQ13).

| ID | Concern | Proposed action |
|----|---------|-----------------|
| G1 | The repository is public and gave no attribution. CC BY 4.0 requires it. | Add `DATA_NOTICE.md` with creator, DOI, licence and changes made. |
| G2 | No direct identifiers, but 334 of 450 rows are unique on age, gender, cohort and month. Five patients are 90 or older. | Treat rows as sensitive even though the source is public: aggregate-only dashboard and exports, small-cell suppression, synthetic data for tests and AI demos. |
| G3 | The dashboard offered a row-level table and CSV download. | Turn off by default. |
| G4 | `static_dashboard.html` embedded record-level value arrays. | Regenerate from aggregates only. |
| G5 | Raw and derived CSVs are in Git history. | **Do not rewrite history.** The source is openly licensed. If you prefer not to redistribute rows, the safe option is to delete the CSVs from the current tree, fetch from the DOI at build time, and only then decide whether a history rewrite is worth breaking existing clones. |
| G6 | The project has no software licence. | Owner's choice; not added. |

## Highest-value changes for the target roles

1. Fix D1 to D5. A reviewer who finds them would discount everything else.
2. Reconcile results against the published tables. This is direct evidence of validation skill.
3. Document question, cohorts, metric definitions and traceability.
4. Test the pipeline and metrics, and run the tests in CI.
5. Add an aggregate data mart with SQL for BI roles.

## Plan

| Stage | Files | Acceptance criteria | Main risk |
|-------|-------|---------------------|-----------|
| 1. Pipeline and quality | `plc/`, `prepare_data.py`, `tests/` | Schema, range, duplicate and reconciliation checks run; no rows dropped; tests pass on synthetic data | `Cancer` flag meaning is inferred from reconciliation |
| 2. Statistics | `plc/stats.py`, `plc/metrics.py`, `docs/analysis_plan.md` | Every metric has an ID, definition, interval where suitable; published values reproduced or the gap listed | Over-reading many unadjusted tests |
| 3. Dashboard and reporting | `app.py`, `generate_static_dashboard.py`, `reports/` | All 450 records by default; no row-level output; executive summary generated from metrics | Filtering can still allow differencing of small groups |
| 4. BI and SQL | `sql/`, `plc/mart.py` | SQL results equal Python results | No BI tool has opened the files |
| 5. AI narrative | `plc/narrative.py` | Only aggregates sent; unsupported numbers rejected; output labelled; works without a model | A grounded number can still be described wrongly, so human review stays required |
| 6. Documentation and CI | `README.md`, `docs/`, `.github/` | Setup from a clean clone works; CI runs lint, tests and a reproducibility check | CI is untested until pushed |

## Where each stage ended up

| Stage | Status on branch `feature/clinical-outcomes-portfolio` |
|-------|--------|
| 1-4 | Built and tested locally |
| 5 | Built; tested with stand-ins and a local server, **not against the live API** |
| 6 | Built; CI passed on GitHub on 30 December 2026; nothing is deployed |

## Deliberately out of scope

- **Difference-in-differences:** there is no unexposed comparison group.
- **Propensity methods:** exposure is calendar period, and stage and size are plausible consequences of it.
- **Interrupted time series:** 12 monthly points per period is too few to model trend and season.
- **Financial impact or ROI:** the data has no cost fields.
- **HEDIS, STAR ratings, US claims platforms, sports or ticketing tooling:** none fit a UK single-centre cancer audit.
