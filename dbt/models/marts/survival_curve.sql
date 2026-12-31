-- Kaplan-Meier product-limit estimate, one row per distinct death time.
{{ config(materialized='view') }}

with times as (
    select
        population,
        cohort_key,
        survival_months as event_time,
        count(*) filter (where died = 1) as deaths,
        count(*) as leaving
    from {{ ref('population_referral') }}
    group by all
),

risk as (
    -- At risk at time t: everyone whose follow-up is t or longer, censored ones included.
    select
        *,
        sum(leaving) over (
            partition by population, cohort_key order by event_time desc
            rows between unbounded preceding and current row
        ) as at_risk
    from times
)

select
    population,
    cohort_key,
    event_time,
    at_risk,
    deaths,
    case
        when bool_or(deaths = at_risk) over so_far then 0.0 -- ln(0) is undefined
        else exp(sum(ln(nullif(1 - deaths / cast(at_risk as double), 0))) over so_far)
    end as survival
from risk
where deaths > 0
window so_far as (partition by population, cohort_key order by event_time rows between unbounded preceding and current row)
