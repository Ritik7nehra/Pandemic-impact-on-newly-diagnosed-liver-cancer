-- Cohort values for the metric IDs that are counts, rates, medians, means or survival estimates.
-- Intervals, tests and Cox models stay in Python. UNSUPPRESSED: do not publish this table.
with spine as (
    select p.population, c.cohort_key, c.cohort
    from (values ('All PLC'), ('HCC'), ('ICC')) as p (population)
    cross join {{ ref('dim_cohort') }} as c
),

totals as (
    select
        s.population,
        s.cohort_key,
        s.cohort,
        count(r.referral_key) as n,
        count(*) filter (where r.route = 'Symptomatic') as symptomatic,
        count(*) filter (where r.route = 'Surveillance') as surveillance,
        count(*) filter (where r.route = 'Incidental') as incidental,
        count(r.advanced_stage) as staged,
        count(*) filter (where r.advanced_stage) as advanced,
        count(r.bleed) as bleed_recorded,
        count(*) filter (where r.bleed) as bled,
        count(r.treatment_key) as treatment_recorded,
        count(*) filter (where r.treatment_category = 'Curative intent') as curative,
        count(*) filter (where r.treatment_category = 'Supportive care') as supportive,
        count(r.consistent_surveillance) as adherence_recorded,
        count(*) filter (where r.consistent_surveillance) as consistent,
        count(r.performance_status) as ps_recorded,
        count(*) filter (where r.performance_status <= 1) as ps_0_1,
        count(*) filter (where r.gender = 'M') as male,
        count(r.cirrhosis) as cirrhosis_recorded,
        count(*) filter (where r.cirrhosis) as cirrhotic,
        median(r.tumour_size_mm) as median_size,
        avg(r.tumour_size_mm) as mean_size,
        count(r.tumour_size_mm) as sized,
        median(r.months_to_treatment) as median_wait,
        count(r.months_to_treatment) as waits,
        median(r.age_years) as median_age,
        count(r.age_years) as aged,
        max(r.survival_months) as longest_follow_up
    from spine as s
    left join {{ ref('population_referral') }} as r using (population, cohort_key)
    group by all
),

proportions (metric_id, population, cohort, numerator, denominator) as (
    select 'M02', population, cohort, symptomatic, n from totals
    union all select 'M03', population, cohort, surveillance, n from totals
    union all select 'M04', population, cohort, incidental, n from totals
    union all select 'M08', population, cohort, advanced, staged from totals where population <> 'All PLC'
    union all select 'M11', population, cohort, bled, bleed_recorded from totals where population = 'HCC'
    union all select 'M12', population, cohort, curative, treatment_recorded from totals
    union all select 'M13', population, cohort, supportive, treatment_recorded from totals
    union all select 'M15', population, cohort, consistent, adherence_recorded from totals where population = 'HCC'
    union all select 'M24', population, cohort, ps_0_1, ps_recorded from totals
    union all select 'M25', population, cohort, male, n from totals
    union all select 'M26', population, cohort, cirrhotic, cirrhosis_recorded from totals where population = 'HCC'
),

continuous (metric_id, population, cohort, value, denominator) as (
    select 'M06', population, cohort, median_size, sized from totals
    union all select 'M07', population, cohort, mean_size, sized from totals
    union all select 'M14', population, cohort, median_wait, waits from totals
    union all select 'M23', population, cohort, median_age, aged from totals
),

horizons (metric_id, horizon) as (
    values ('M16', 6.0), ('M17', 9.0)
),

follow_up as (
    select
        h.metric_id,
        h.horizon,
        s.population,
        s.cohort_key,
        s.cohort,
        count(r.referral_key) as n,
        count(*) filter (where r.died = 0 and r.survival_months < h.horizon) as censored_before,
        count(*) filter (where r.survival_months > h.horizon or (r.died = 0 and r.survival_months >= h.horizon)) as alive_at,
        max(r.survival_months) as longest
    from spine as s
    cross join horizons as h
    left join {{ ref('population_referral') }} as r using (population, cohort_key)
    group by all
),

at_horizon as (
    select
        h.metric_id,
        k.population,
        k.cohort_key,
        arg_max(k.survival, k.event_time) as survival
    from horizons as h
    inner join {{ ref('survival_curve') }} as k on k.event_time <= h.horizon
    group by all
),

survival_rates as (
    select
        f.metric_id,
        f.population,
        f.cohort,
        -- An exact proportion when nobody is censored before the horizon, otherwise Kaplan-Meier.
        case
            when f.censored_before = 0 then 100.0 * f.alive_at / nullif(f.n, 0)
            when f.longest >= f.horizon then 100.0 * coalesce(a.survival, 1.0)
        end as value,
        case when f.n > 0 and f.censored_before = 0 then f.alive_at end as numerator,
        f.n as denominator
    from follow_up as f
    left join at_horizon as a using (metric_id, population, cohort_key)
),

median_survival as (
    -- First death time at which the curve is at or below 50%.
    select population, cohort_key, min(event_time) filter (where survival <= 0.5 + 1e-9) as months
    from {{ ref('survival_curve') }}
    group by all
),

steps as (
    select
        population,
        cohort_key,
        event_time,
        survival,
        lag(event_time, 1, 0.0) over (partition by population, cohort_key order by event_time) as previous_time,
        lag(survival, 1, 1.0) over (partition by population, cohort_key order by event_time) as previous_survival
    from {{ ref('survival_curve') }}
    where event_time <= 9
),

areas as (
    select
        population,
        cohort_key,
        sum((event_time - previous_time) * previous_survival) as area_to_last_death,
        max(event_time) as last_death,
        arg_max(survival, event_time) as last_survival
    from steps
    group by all
),

censored_at_end as (
    select s.population, s.cohort_key, count(*) filter (where r.survival_months = s.longest_follow_up and r.died = 0) as n
    from totals as s
    inner join {{ ref('population_referral') }} as r using (population, cohort_key)
    group by all
),

restricted_mean as (
    -- Area under the curve up to 9 months. Undefined if follow-up stops earlier with someone still alive.
    select
        s.population,
        s.cohort,
        case
            when s.n > 0 and (s.longest_follow_up >= 9 or c.n = 0)
                then coalesce(a.area_to_last_death, 0) + (9 - coalesce(a.last_death, 0)) * coalesce(a.last_survival, 1)
        end as value,
        s.n as denominator
    from totals as s
    left join areas as a using (population, cohort_key)
    left join censored_at_end as c using (population, cohort_key)
)

select 'M01' as metric_id, population, cohort, cast(n as double) as value, n as numerator, cast(null as bigint) as denominator
from totals
union all
select metric_id, population, cohort, 100.0 * numerator / nullif(denominator, 0), numerator, denominator
from proportions
union all
select metric_id, population, cohort, value, null, denominator
from continuous
union all
select metric_id, population, cohort, value, numerator, denominator
from survival_rates
union all
select 'M18', s.population, s.cohort, m.months, null, s.n
from totals as s
left join median_survival as m using (population, cohort_key)
union all
select 'M19', population, cohort, value, null, denominator
from restricted_mean
