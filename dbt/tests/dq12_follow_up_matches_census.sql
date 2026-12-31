{{ config(severity='warn') }}
-- Living patients should have been followed from their window month to the census date (within 1 month).
with alive as (
    select
        Survival_fromMDM as observed,
        cast(trunc(Month) as integer) as window_month,
        case when Year in ('Prepandemic', 'Pre-pandemic') then 2019 when Year = 'Pandemic' then 2020 end as first_year
    from {{ ref('stg_referrals') }}
    where Alive_Dead = 'Alive' and Month between 1 and 12
)
select observed
from alive
where first_year is not null
  and abs(
      observed - date_diff(
          'day',
          make_date(first_year + cast(window_month > 10 as integer), (window_month + 1) % 12 + 1, 15),
          date '2021-11-29'
      ) / 30.4375
  ) > 1
