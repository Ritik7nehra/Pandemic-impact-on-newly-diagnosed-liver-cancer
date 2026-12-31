-- Counts and the two rates. Reported cases minus exceptions is the same as met plus not met.
with counts as (
    select
        count(*) as eligible,
        coalesce(sum(case when status = 'met' then 1 else 0 end), 0) as met,
        coalesce(sum(case when status = 'exception' then 1 else 0 end), 0) as exceptions,
        coalesce(sum(case when status = 'not_met' then 1 else 0 end), 0) as not_met,
        coalesce(sum(case when status = 'not_reported' then 1 else 0 end), 0) as not_reported,
        coalesce(sum(case when met_without_imaging_claim then 1 else 0 end), 0) as met_without_imaging_claim,
        coalesce(sum(case when imaging_contradicts_code then 1 else 0 end), 0) as imaging_contradicts_code
    from {{ ref('sim_measure_patient') }}
)

select
    *,
    100.0 * (met + exceptions + not_met) / nullif(eligible, 0) as data_completeness_pct,
    100.0 * met / nullif(met + not_met, 0) as performance_pct
from counts
