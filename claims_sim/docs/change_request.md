# Change request: CR-SIM-001 (fictional)

**Simulated, synthetic data, no access to CMS systems.**

A made-up exercise. No organisation raised it and the change has **not** been implemented.

| Field | Value |
|-------|-------|
| Raised by | Fictional hepatology service manager |
| Request | "Show how many patients were imaged about every six months, not just once a year." |
| Why | The specification's own recommendation text cites six-monthly screening (AASLD, 2023), while measure 401 counts one image in 12 months |
| Affects | `measure.sql`, report, test cases |
| Status | Assessed; not implemented |

## Impact

| Area | Impact |
|------|--------|
| Definition | 401 must not change. This would be a new indicator with its own name, never reported as 401 |
| Rule to agree | What gap between two images counts. A clinician has to set it |
| Data | Judging the first interval of a year needs imaging from the year before, which the current extract does not generate |
| Code | A new view counting imaging dates per patient; new report section |
| Tests | New cases: one image, two close together, two well apart, a pair spanning two years |
| Risk | Readers may mistake the new figure for the CMS measure |

## Recommendation

Add it as a separate secondary indicator once a clinician has agreed the gap. Leave measure 401 as specified.
