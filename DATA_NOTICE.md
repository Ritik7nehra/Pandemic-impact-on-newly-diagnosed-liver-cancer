# Data source and licence

`covid-liver.csv` comes from the dataset published with this study:

- **Dataset:** Daniel Geh and Helen Reeves, *Newcastle DATASET PLC 2019-2021.xlsx*, Newcastle University, [doi:10.25405/data.ncl.19590727.v2](https://doi.org/10.25405/data.ncl.19590727.v2)
- **Licence:** [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/)
- **Study:** Geh D, Watson R, et al. *COVID-19 and liver cancer: lost patients and larger tumours.* BMJ Open Gastroenterology 2022. [doi:10.1136/bmjgast-2021-000794](https://doi.org/10.1136/bmjgast-2021-000794)

## Changes made

- The file here is a CSV. Its 450 records and 27 columns match the published spreadsheet cell for cell (checked 30 December 2026 with `python -m plc.source`).
- Category numbers are replaced by labels (`reference/codebook.csv`), both blank markers (`-99` and `#NULL!`) by `NA`, and the record-number column and empty padding rows are left out. The deposit has no codebook; the labels agree with the paper's counts except for `Date_incident_surveillance_scan` and `Prev_known_cirrhosis`, which the paper does not report.
- `covid_liver_clean.csv` adds derived fields to it (see `data_dictionary.csv`). No rows are removed and no values are imputed.
- `reports/`, `analysis_summary.md`, `static_dashboard.html`, `excel/liver_outcomes.xlsx`, `bi/data/`, `bi/tableau/` and `docs/screenshots/` hold aggregates computed from it, including the model coefficients in `reports/r_crosscheck.csv` and `reports/statistics.md`.
- `reference/published_values.csv` transcribes summary figures from the study for comparison. Counts of 1 to 4, and those that would give one away, are left out.

## What the authors state

Their README says the study was approved as an audit by the NUTH Research and Development Department (audits 10170 and 10148; Caldicott register 7606).

This project is independent. The dataset's authors and Newcastle University have not reviewed or endorsed it.

The licence above covers the data, not this repository's code, which is under the [MIT licence](LICENSE).
