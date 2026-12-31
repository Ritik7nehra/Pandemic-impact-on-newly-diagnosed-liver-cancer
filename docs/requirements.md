# Requirements and cohort definition

This document was written for a portfolio project, after the study was published. **No stakeholder was interviewed.** The roles and needs below are assumptions that show how the analysis would be scoped.

## Problem

A regional liver cancer service wants to know what changed for newly referred patients in the first pandemic year, so that it can see where access or pathway work may be needed.

## Research question

Among people referred to the Newcastle-upon-Tyne Hospitals HPB multidisciplinary team (MDT) with newly diagnosed primary liver cancer, how did referral volume, presentation, disease extent, first treatment and survival differ between March 2019-February 2020 and March 2020-February 2021?

Secondary questions: does the pattern differ between hepatocellular carcinoma (HCC) and intrahepatic cholangiocarcinoma (ICC), and did surveillance adherence change?

The question is descriptive. It does not ask whether the pandemic caused a change.

## Stakeholders and needs (assumed)

| Role | Needs to decide | Needs from the analysis |
|------|-----------------|-------------------------|
| HPB clinical lead | Whether patients are arriving later | Stage, size and presentation with uncertainty |
| Service manager | Where capacity or pathway effort goes | Volume, waiting time, treatment mix |
| Surveillance coordinator | Whether recall needs work | Surveillance detection and adherence |
| BI analyst | How to refresh and reuse the numbers | Stable metric definitions, a data model, reproducible builds |
| Information governance lead | Whether outputs are safe to share | Aggregate-only outputs and a documented data source |

## Cohort

| Item | Definition |
|------|------------|
| Population | Referrals to the centre's HPB MDT with a new diagnosis of primary liver cancer (HCC or ICC), as recorded in the published dataset |
| Index date | First MDT discussion, which the study treats as the date of diagnosis |
| Pre-pandemic window | 1 March 2019 to 29 February 2020 |
| Pandemic window | 1 March 2020 to 28 February 2021 |
| Survival censoring date | 29 November 2021 |
| Inclusion | Every row in the published file |
| Exclusion | **This project applies none.** Any case selection happened before publication; see the paper's methods |
| Cancer type | `Cancer` = Y is HCC, N is ICC |
| Unit of analysis | One row per referral. The file has no patient identifier |

Each metric has its own denominator, because fields are recorded for different groups. For example, stage percentages use only records with a stage, and surveillance adherence uses only programme patients with adherence recorded. See [lineage.md](lineage.md).

## Metric definitions

Metrics M01 to M26 are defined once in [`plc/metrics.py`](../plc/metrics.py). The generated [lineage table](lineage.md) lists definition, source fields, method and where each is shown. `reports/bi/dim_metric.csv` holds the same definitions for BI tools.

## Assumptions

| ID | Assumption | Basis | If wrong |
|----|------------|-------|----------|
| A1 | `Cancer` = Y means HCC | Gives the published counts (HCC 190 and 120, ICC 76 and 64). Not confirmed against a data dictionary from the authors | Type-specific results are wrong |
| A2 | `Month` 1 is March, the first month of the window | Follow-up of living patients falls steadily with the month code and matches the censoring date | Monthly charts are mislabelled |
| A3 | A blank value means not recorded, not "no" | Fields are blank for whole groups, such as cirrhosis in ICC | Denominators are wrong |
| A4 | Living patients are censored at `Survival_fromMDM` | Consistent with the study's censoring date | Survival estimates are biased |
| A5 | `Time_MDM_1st_treatment` is in months | Medians reproduce the published waiting times, apart from one ICC value ([analysis_plan.md](analysis_plan.md#comparison-with-the-published-study)) | Waiting times are mis-scaled |

## Requirements

| ID | Requirement |
|----|-------------|
| REQ-01 | Report referrals by cancer type and window, with a rate ratio and interval |
| REQ-02 | Describe how patients presented, and compare the windows |
| REQ-03 | Compare disease extent: tumour size, stage and haemorrhage |
| REQ-04 | Compare first treatment and waiting time |
| REQ-05 | Compare survival in a way that handles censoring and unequal follow-up |
| REQ-06 | Describe surveillance adherence among HCC programme patients |
| REQ-07 | Describe case mix, so readers can judge whether the groups are alike |
| REQ-08 | Check the source data before producing any result, and stop on errors |
| REQ-09 | Rebuild prepared data and reports from the source with one command, and detect stale outputs |
| REQ-10 | Include every record by default, and allow subgroup exploration |
| REQ-11 | Show and export aggregates only, hiding small counts |
| REQ-12 | Produce an executive summary whose numbers come from the metric definitions |
| REQ-13 | Optionally draft wording with an AI model without letting it change or invent numbers |
| REQ-14 | Demonstrate the project without study data |
| REQ-15 | Offer the data as a simple analytical model with SQL that agrees with Python |
| REQ-16 | Show that the repository data matches the authors' published file |
| REQ-17 | Rebuild the data model in SQL with dbt, run the data checks there and show it agrees with Python |
| REQ-18 | Show claims analysis and a quality measure on fabricated records, labelled as a simulation |
| REQ-19 | Offer an Excel workbook that reconciles with Python and holds no patient rows |
| REQ-20 | Check the survival and regression results independently in R, and test the proportional-hazards assumption |
| REQ-21 | Model symptomatic presentation and 9-month death with internal validation, for description only |
| REQ-22 | State what the group sizes could detect, and design a hypothetical reminder trial analysed on simulated data |
| REQ-23 | Show whether monthly referrals left their usual variation, and set out how surveillance could be improved |
| REQ-24 | Offer the same figures, keyed on metric ID, to Tableau, Power BI and a cloud warehouse, from aggregates and made-up records only |
| REQ-25 | List each demonstrated skill with its evidence file and status, and show screenshots of aggregate views only |
| REQ-26 | Offer an interactive page that needs no server and holds only suppressed aggregates |

[traceability.md](traceability.md) links each requirement to code and tests.

## Use cases

| ID | Actor | Goal | Main steps | Result |
|----|-------|------|------------|--------|
| UC-01 | Clinical lead | See whether presentation changed | Open the dashboard, read *Pandemic impact* | Route, size and stage with intervals |
| UC-02 | Service manager | Look at one subgroup | Filter by type or route; selections under 20 records are withheld | Aggregate charts for the subgroup |
| UC-03 | Analyst | Put results in a paper or slide | Download aggregate CSV or the executive summary | Suppressed, traceable figures |
| UC-04 | Analyst | Refresh after a data change | `python run_analysis.py`, review the differences, commit | Updated reports, or a stop on a quality error |
| UC-05 | Analyst | Draft a narrative | `python -m plc.narrative`, optionally `--llm` | Labelled text citing metric IDs |
| UC-06 | Data steward | Judge data quality | Read `reports/data_quality.md` or the dashboard tab | Check counts and missingness |

## Limitations

See [analysis_plan.md](analysis_plan.md#bias-and-limitations).
