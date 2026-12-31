{{ config(severity='warn') }}
-- No patient ID exists, so repeat patients cannot be detected; this finds identical rows only.
{% set columns = source_columns() %}
select copy
from (
    select
        row_number() over (
            partition by {{ (columns['text'] + columns['integer'] + columns['number']) | join(', ') }}
            order by record_number
        ) as copy
    from {{ ref('stg_referrals') }}
)
where copy > 1
