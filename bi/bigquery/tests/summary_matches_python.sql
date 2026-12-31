-- The counts and rates equal the Python ones.
select s.eligible
from {{ ref('sim_measure_summary') }} as s
cross join {{ ref('sim_expected_summary') }} as e
where s.eligible <> e.eligible
   or s.met <> e.met
   or s.exceptions <> e.exceptions
   or s.not_met <> e.not_met
   or s.not_reported <> e.not_reported
   or s.met_without_imaging_claim <> e.met_without_imaging_claim
   or s.imaging_contradicts_code <> e.imaging_contradicts_code
   or abs(s.data_completeness_pct - e.data_completeness_pct) > 0.000001
   or abs(s.performance_pct - e.performance_pct) > 0.000001
