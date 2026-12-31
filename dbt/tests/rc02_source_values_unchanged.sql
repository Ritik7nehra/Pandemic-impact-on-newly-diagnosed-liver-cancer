-- The derived model must carry every cleaned source value through unchanged, in both directions.
{% set columns = source_columns() %}
{% set names = ['record_number'] + columns['text'] + columns['integer'] + columns['number'] %}
(select {{ names | join(', ') }} from {{ ref('stg_referrals') }} except all select {{ names | join(', ') }} from {{ ref('int_referrals') }})
union all
(select {{ names | join(', ') }} from {{ ref('int_referrals') }} except all select {{ names | join(', ') }} from {{ ref('stg_referrals') }})
