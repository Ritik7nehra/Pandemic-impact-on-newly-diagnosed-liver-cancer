# Simulated measure report

**Simulated, synthetic data, no access to CMS systems.** Every record is fabricated and every probability behind it is invented, so these figures say nothing about real care.

Measure: an independent implementation of [CMS MIPS Quality ID 401](https://qpp.cms.gov/docs/QPP_quality_measure_specifications/CQM-Measures/2026_Measure_401_MIPSCQM.pdf) (2026), not certified or validated. Measurement period 2026. 800 fabricated beneficiaries, seed 20260101.

## Claim journey

| Step | Stands in for the role of | Claim lines rejected |
|---|---|---|
| Provider enrolment check | PECOS | 23 |
| Professional claim edits | MCS | 21 |
| Eligibility and history check | CWF | 70 |

| Code | Reason | Claim lines |
|---|---|---|
| PE01 | Billing provider unknown or not enrolled on the service date | 23 |
| CE01 | Required field missing | 0 |
| CE02 | Service dates out of order or in the future | 10 |
| CE03 | Diagnosis code badly formed | 11 |
| CE04 | Negative allowed amount | 0 |
| EH01 | Beneficiary not found | 0 |
| EH02 | Not covered by Part B fee-for-service on the service date | 48 |
| EH03 | Service date after date of death | 12 |
| EH04 | Duplicate of an accepted claim | 10 |

## Ledger reconciliation

The ledger step stands in for the role of HIGLAS. Amounts are invented.

|  | Claim lines | Amount |
|---|---|---|
| Submitted | 1164 | 178,984.85 |
| Posted | 1050 | 160,541.01 |
| Rejected | 114 | 18,443.84 |

Submitted equals posted plus rejected: **yes**.

## Measure

| Eligible | Met | Exception | Not met | Not reported |
|---|---|---|---|---|
| 244 | 152 | 24 | 32 | 36 |

- Data completeness: **85.25%** (met, exception or not met, out of eligible)
- Performance rate: **82.61%** (met, out of met plus not met)

## Disagreements between reported codes and claims

- Reported as met with no imaging claim in the period: 12
- Imaging claim present but reported as exception or not met: 4

Counts are not suppressed: no record here describes a person.
