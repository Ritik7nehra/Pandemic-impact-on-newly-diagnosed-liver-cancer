# Requirements and acceptance criteria

**Simulated, synthetic data, no access to CMS systems.**

A portfolio exercise. No organisation asked for this and no user has accepted it. Test cases are in [uat_test_cases.md](uat_test_cases.md); test names are in `tests/test_claims_sim.py`.

| ID | Requirement | Accepted when | Evidence |
|----|-------------|---------------|----------|
| CS-01 | Use fabricated records only | No study file or study code is read; identifiers begin `SIM-` | `test_the_simulation_never_touches_the_study_data`, `test_generated_records_are_repeatable_and_visibly_fabricated` |
| CS-02 | Label every document as simulated | Each carries the banner | `test_every_document_carries_the_banner` |
| CS-03 | Reject claims from providers not enrolled on the service date | PE01 | UAT-19 |
| CS-04 | Reject badly formed claims | CE01 to CE04 | UAT-20 to UAT-23 |
| CS-05 | Reject claims that fail eligibility or history | EH01 to EH04 | UAT-24 to UAT-28 |
| CS-06 | Account for every claim line and amount | Submitted = posted + rejected | `test_ledger_reconciles_and_notices_a_lost_or_altered_posting` |
| CS-07 | Apply the eligibility criteria of measure 401 | Age, both diagnoses, visit, dates | UAT-11 to UAT-17 |
| CS-08 | Classify each eligible patient, most favourable outcome first | Met, exception, not met or not reported | UAT-01 to UAT-10, UAT-18 |
| CS-09 | Compute both rates as the specification does | Its worked example gives 87.50% and 66.67% | `test_specification_sample_calculation`, `test_no_eligible_patients_gives_no_rate` |
| CS-10 | Show disagreements between reported codes and claims | Both kinds are counted | UAT-05, UAT-10 |
| CS-11 | Check the SQL independently | A second version in Python gives the same result per patient | `test_sql_matches_a_python_version_of_the_measure` |
| CS-12 | Treat end dates as covered | Enrolment, cover, death and period boundaries are included | `test_boundary_dates_are_accepted` |
