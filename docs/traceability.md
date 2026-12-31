# Traceability: requirement to analysis to test

`tests/test_docs.py` checks that every requirement has a row here and that every test and metric named below exists. It does not judge whether a test is sufficient.

| Requirement | Analysis or code | Tests |
|-------------|------------------|-------|
| REQ-01 Referral volume | M01 | `test_referrals_add_up`, `test_cohort_counts_match_the_paper`, `test_rate_ratio_of_equal_counts_is_one`, `test_query_matches_python` |
| REQ-02 Presentation | M02, M03, M04, M05 | `test_presentation_shares_total_100`, `test_newcombe_matches_published_worked_example`, `test_chi_square_uses_monte_carlo_for_small_counts_and_repeats` |
| REQ-03 Disease extent | M06, M07, M08, M09, M10, M11 | `test_published_reconciliation_does_not_get_worse`, `test_hcc_stage_p_value_does_not_follow_from_the_printed_counts`, `test_chi_square_matches_scipy_for_large_counts`, `test_wilson_interval` |
| REQ-04 Treatment and waiting | M12, M13, M14 | `test_treatment_category`, `test_query_matches_python`, `test_published_reconciliation_does_not_get_worse` |
| REQ-05 Survival | M16, M17, M18, M19, M20, M21, M22 | `test_kaplan_meier_matches_scipy`, `test_median_is_first_time_at_or_below_half`, `test_log_rank_matches_scipy`, `test_survival_is_exact_without_early_censoring`, `test_survival_uses_kaplan_meier_with_early_censoring`, `test_restricted_mean_without_censoring_is_mean_of_truncated_times`, `test_cox_ratio_matches_a_direct_partial_likelihood`, `test_nobody_is_censored_before_the_nine_month_horizon`, `test_icc_survival_reproduces_the_paper` |
| REQ-06 Surveillance | M15 | `test_every_metric_is_computed_for_its_populations` |
| REQ-07 Case mix | M23, M24, M25, M26 | `test_every_metric_is_computed_for_its_populations` |
| REQ-08 Data checks | `plc/quality.py`: DQ01-DQ13, RC01-RC05 | `test_bad_values_stop_the_pipeline`, `test_out_of_range_and_duplicates_are_warnings`, `test_missing_column_short_circuits`, `test_follow_up_check_finds_a_short_follow_up`, `test_reconciliation_detects_altered_values`, `test_reconciliation_detects_dropped_rows`, `test_source_file_passes_all_error_checks` |
| REQ-09 Reproducibility | `prepare_data.py`, `run_analysis.py` | `test_committed_clean_file_matches_the_pipeline`, `test_committed_reports_are_up_to_date`, `test_no_rows_dropped_and_missing_values_stay_missing`, `test_dictionary_covers_every_output_column` |
| REQ-10 Complete default view | `app.py` | `test_default_view_includes_every_record`, `test_icc_patients_can_be_viewed_alone`, `test_narrow_filters_do_not_break_the_page` |
| REQ-11 Aggregate and suppressed outputs | `plc/privacy.py`, `app.py` | `test_small_cells_and_small_complements_are_hidden`, `test_second_cell_is_hidden_so_the_first_cannot_be_subtracted`, `test_change_row_is_hidden_when_a_cohort_is`, `test_suppressed_counts_hide_two_cells_per_row`, `test_distribution_never_reports_a_small_count`, `test_hidden_cells_never_add_up_to_a_small_count`, `test_a_cohort_that_is_small_altogether_shows_no_bar`, `test_small_selection_shows_nothing`, `test_row_level_data_is_off_by_default` |
| REQ-12 Executive summary | `plc/report.py` | `test_committed_reports_are_up_to_date` |
| REQ-13 Grounded AI wording | `plc/narrative.py` | `test_facts_carry_no_values`, `test_bad_wording_is_rejected`, `test_sentence_rules`, `test_a_model_cannot_drop_or_invent_a_result`, `test_accepted_draft_is_labelled_and_numbers_come_from_the_table`, `test_incomplete_responses_fall_back`, `test_request_through_the_real_sdk_against_a_local_server` |
| REQ-14 Demo without study data | `plc/synthetic.py` | `test_synthetic_data_has_no_errors`, `test_runs_on_synthetic_data`, `test_command_line_uses_synthetic_data_unless_told_otherwise` |
| REQ-15 SQL and data model | `sql/`, `plc/mart.py` | `test_every_query_is_tested`, `test_query_matches_python`, `test_fact_table_keeps_every_record`, `test_monthly_referrals_match_pandas`, `test_treatment_ranking_counts_every_record`, `test_change_by_cancer_type_matches_m01`, `test_analysis_queries_hide_small_counts` |
| REQ-16 Source file check | `plc/source.py`, `reference/codebook.csv` | `test_matching_files_pass`, `test_a_changed_cell_is_counted_in_its_column`, `test_source_command_prints_counts_not_values`, `test_codebook_covers_every_label_in_the_repository_file` |
| REQ-17 dbt models | `dbt/` | `test_derived_rows_match_python`, `test_check_counts_match_python`, `test_metrics_match_python`, `test_columns_and_cohorts_match_the_python_contract`, `test_codebook_covers_exactly_the_allowed_values`, `test_a_failed_error_check_stops_the_build`, `test_lineage_diagram_matches_the_project` |
| REQ-18 Claims and measure simulation | `claims_sim/` | `test_scenario`, `test_specification_sample_calculation`, `test_sql_matches_a_python_version_of_the_measure`, `test_ledger_reconciles_and_notices_a_lost_or_altered_posting`, `test_the_simulation_never_touches_the_study_data` |
| REQ-19 Excel workbook | `plc/excel.py`, `excel/` | `test_committed_workbook_matches_the_script`, `test_the_builder_never_reads_the_study_file`, `test_hidden_values_stay_hidden`, `test_study_changes_agree_within_their_tolerance`, `test_workbook_carries_no_local_paths_or_personal_details` |
| REQ-20 R cross-check | `r/crosscheck.R`, `plc/crosscheck.py` | `test_r_and_python_agree`, `test_crosscheck_reports_a_changed_or_missing_value`, `test_a_new_r_run_must_match_the_committed_one`, `test_proportional_hazards_is_tested_for_every_cox_model`, `test_hazards_verdict_reports_a_violation` |
| REQ-21 Logistic models | `plc/models.py` | `test_bootstrap_removes_optimism_from_predictors_that_mean_nothing`, `test_c_statistic_matches_counting_pairs`, `test_death_model_leaves_out_unknown_outcomes`, `test_models_match_the_stated_size_limits`, `test_risk_fifths_hide_small_counts`, `test_statistics_report_is_up_to_date` |
| REQ-22 Design and simulated trial | `plc/power.py`, `docs/experiment_protocol.md` | `test_detectable_difference_has_the_target_power`, `test_detectable_hazard_ratio_matches_the_textbook_event_count`, `test_trial_sample_size_gives_the_target_power_and_false_positive_rate`, `test_simulated_trial_is_reproducible_and_checks_the_allocation`, `test_protocol_states_the_computed_sample_size_and_that_it_is_hypothetical` |
| REQ-23 Quality improvement | `plc/spc.py`, `app.py`, `docs/quality_improvement.md`, M01 | `test_limits_match_hand_calculation`, `test_a_point_on_a_limit_is_not_outside_it`, `test_shift_needs_eight_and_skips_points_on_the_centre_line`, `test_trend_needs_six_and_counts_repeats_once`, `test_two_of_three_must_be_on_the_same_side`, `test_fifteen_points_close_to_the_centre_are_flagged`, `test_study_chart`, `test_document_results_are_up_to_date`, `test_a_month_with_a_small_count_is_not_charted`, `test_chart_marks_signals_by_shape`, `test_improvement_material_is_labelled`, `test_quality_improvement_tab_ignores_filters` |
| REQ-24 BI tools and cloud | `plc/bi.py`, `plc/tableau.py`, `bi/`, `requirements-tableau.txt`, `requirements-bigquery.txt`, M01-M26 | `test_committed_bi_files_are_up_to_date`, `test_the_two_facts_hold_every_reported_value_once`, `test_no_small_count_is_exported`, `test_workbook_holds_only_the_aggregate_table`, `test_extract_matches_the_table`, `test_dax_refers_to_real_columns_measures_and_metrics`, `test_power_bi_readme_figures_match_the_data`, `test_cloud_project_cannot_reach_study_rows`, `test_cloud_models_give_the_python_results` |
| REQ-25 Portfolio evidence | `README.md`, `docs/screenshots/`, `LICENSE` | `test_every_skill_points_to_files_that_exist`, `test_every_readme_link_resolves`, `test_screenshots_in_the_readme_are_the_committed_ones`, `test_licence_is_present` |

## Gaps

- The screenshots and the skill statuses (REQ-25) were judged by eye. The tests check only that the files exist.
- The Power BI files (REQ-24) have never been loaded into Power BI. Their tests check only that the names they use exist.
- The Tableau workbook (REQ-24) was checked by eye in Tableau once; no automated test draws it. The test that reads the extract is skipped unless `requirements-tableau.txt` is installed, as it is in CI.
- The cloud models (REQ-24) are tested on DuckDB only.
- The driver diagram and improvement cycle (REQ-23) are drafts that have not been used or reviewed by any clinical service.
- The pytest comparison for REQ-20 uses the committed R results. Only the `r-crosscheck` CI job, or running `r/crosscheck.R` yourself, runs R.
- The logistic models (REQ-21) are validated by bootstrap on the same data. They have not been tested on any other patients.
- Excel formulas (REQ-19) were calculated in Excel by hand on 30 December 2026; no automated test calculates them. The Power Query script ran in Excel only on rows written into it; file import and refresh are untested.
- The simulation (REQ-18) runs on fabricated records only. Its rules have not been compared with any real claim system, and the measure has not been validated against a certified engine.
- The dbt tests (REQ-17) are skipped unless dbt is installed. In CI only the `dbt` job runs them.
- M15, M23-M26 are checked only for being computed and, where published, by reconciliation. They have no dedicated hand-worked test.
- Charts are not tested for appearance. The dashboard tabs were checked by eye at one window size.
- The narrative has not been tested against the live API.
- The source check is tested on a made-up workbook. The real file is not in the repository, so CI does not repeat the comparison.
