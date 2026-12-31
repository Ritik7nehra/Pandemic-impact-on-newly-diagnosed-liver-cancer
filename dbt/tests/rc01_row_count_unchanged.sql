select source_rows, derived_rows
from (
    select
        (select count(*) from {{ ref('raw_referrals') }}) as source_rows,
        (select count(*) from {{ ref('fct_referral') }}) as derived_rows
)
where source_rows <> derived_rows
