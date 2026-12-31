# Claim journey and quality measure simulation

**Simulated, synthetic data, no access to CMS systems.**

Nothing here is connected to, copied from or tested against any CMS or commercial system, and it is not evidence of hands-on experience with one. Every record is made up.

The liver cancer study holds no claims, and only people who already have cancer, so it cannot measure screening. This folder shows claims analysis and quality measurement on fabricated records instead. It never reads the study files.

```mermaid
flowchart LR
    G[Fabricated enrolment,<br>provider and claim records] --> P[Provider enrolment check]
    P --> E[Professional claim edits]
    E --> H[Eligibility and history check]
    H -->|accepted| L[Ledger posting<br>and reconciliation]
    H -->|accepted| M[Screening measure in SQL]
    L --> R[report.md]
    M --> R
```

## Run it

```bash
python -m claims_sim
```

`python -m claims_sim --check` confirms the committed documents still match the code. `python -m claims_sim.generate` writes the fabricated files, pipe-delimited, to `build/claims_sim/`.

| File | Contents |
|------|----------|
| [generate.py](generate.py) | Seeded record generator |
| [journey.py](journey.py) | Claim checks, rejection codes, ledger and reconciliation |
| [measure.sql](measure.sql) | The measure |
| [scenarios.py](scenarios.py) | Test patients |
| [report.md](report.md) | Results for the generated records |
| [docs/requirements.md](docs/requirements.md) | Requirements and acceptance criteria |
| [docs/interface_mapping.md](docs/interface_mapping.md) | Fields and code sets |
| [docs/uat_test_cases.md](docs/uat_test_cases.md) | Test cases with actual results |
| [docs/change_request.md](docs/change_request.md) | A fictional change request |

## The measure

[CMS MIPS Quality ID 401](https://qpp.cms.gov/docs/QPP_quality_measure_specifications/CQM-Measures/2026_Measure_401_MIPSCQM.pdf) (2026): screening for liver cancer in patients with hepatitis C cirrhosis.

- **Eligible:** aged 18 or over on a visit date, with chronic hepatitis C and cirrhosis, and a visit in the year.
- **Met:** ultrasound, contrast CT or contrast MRI of the abdomen in the year.
- **Exception:** a medical or patient reason for not imaging.
- **Data completeness:** (met + exception + not met) / eligible. **Performance rate:** met / (met + not met).

Choices made here, where this differs from real reporting or the specification leaves room:

1. 401 is a registry measure (a MIPS "clinical quality measure"), not a claims measure, and is normally reported from the medical record. Here it is computed from claims: an imaging claim counts as met, and the three quality data codes stand in for documentation.
2. The two diagnoses may be on any accepted claim in the year, not necessarily the visit claim.
3. Visit and imaging procedure codes (CPT) are licensed, so placeholders beginning `SIM_` replace them.
4. Rejected claims do not count.
5. The measurement period is 2026. On 30 December 2026 no 2027 specification was found at the matching address; 401 is not among the measures listed for removal in 2027 (Appendix D of the CY 2027 Quality Payment Program fact sheet).

This is an independent, non-commercial implementation, not certified or validated. The measure is copyright of the American Medical Association and the American Gastroenterological Association, is provided as is, and needs a licence from them for commercial use.

## What stands in for what

| System | General role | Here |
|--------|--------------|------|
| PECOS | Medicare provider enrolment | One enrolment date check |
| MCS | Part B professional claim processing | Four field edits |
| CWF | Beneficiary eligibility and claim history | Coverage, date of death and duplicate checks |
| HIGLAS | General ledger accounting | One posting per accepted line, reconciled to the cent |

Not simulated, and why:

- **HEDIS and Star Ratings:** the study data cannot compute one, and HEDIS specifications are licensed. A public CMS measure for clinicians is used instead.
- **BISS:** which system this refers to has not been confirmed.
- **Facets, SAP, Palantir:** commercial products; a stand-in would show nothing about them.

## Limits

The checks are far simpler than real claim processing. There are no standard transaction files (837 or 835), fee schedule, cost sharing or adjustments. Field names follow the style of CMS research files but have not been checked against a CMS data dictionary. Rates reflect made-up probabilities.
