select
    row_number() over (order by treatment) as treatment_key,
    treatment,
    category
from (
    select distinct Treatment_grps as treatment, Treatment_Category as category
    from {{ ref('int_referrals') }}
    where Treatment_grps is not null
)
