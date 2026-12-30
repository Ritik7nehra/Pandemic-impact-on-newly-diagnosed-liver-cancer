# Change request: TRAINING EXAMPLE (fictional)

> **This is a made-up exercise to show how a change would be assessed.** No organisation raised it, it is not a CMS or NHS change request, and the change has **not** been implemented.

| Field | Value |
|-------|-------|
| ID | CR-TRAIN-001 |
| Raised by | Fictional service manager |
| Request | "Report 12-month survival instead of 9-month survival." |
| Affects | REQ-05, metric M17 |
| Status | Assessed; recommendation below; not implemented |

## Why the current horizon is 9 months

Every living patient in the file has at least 9 months of follow-up, so 9-month survival is a simple proportion with nobody censored. That is not true at 12 months for pandemic-window patients.

## Impact assessment

| Area | Impact |
|------|--------|
| Method | 12-month survival needs Kaplan-Meier estimates, with censoring in the pandemic group. Valid, but wider uncertainty |
| Definitions | Changing what M17 means would break comparison with earlier reports |
| Code | New metric ID in `plc/metrics.py`; dashboard labels; SQL query `m17_nine_month_survival_pct` would not apply |
| Tests | Horizon test `test_nobody_is_censored_before_the_nine_month_horizon` stays for M17; new test for the censored case |
| Stakeholder risk | Readers may treat 9- and 12-month figures as interchangeable |

## Recommendation

Do not replace M17. Add 12-month survival as a **new, secondary** metric, labelled as a Kaplan-Meier estimate, showing the number still at risk.

## Acceptance criteria

1. M17 values are unchanged.
2. The new metric has its own ID, definition and interval.
3. The number at risk at 12 months is shown for each window, subject to suppression.
4. Reports regenerate cleanly and `python run_analysis.py --check` passes.

## Rollback

Revert the change; no stored data is altered.
