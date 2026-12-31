with source as (
    select case when Year = 'Prepandemic' then 'Pre-pandemic' else Year end as cohort, count(*) as n
    from {{ ref('stg_referrals') }}
    group by all
),
derived as (select Cohort as cohort, count(*) as n from {{ ref('int_referrals') }} group by all)
select cohort
from source
full outer join derived using (cohort)
where source.n is distinct from derived.n
