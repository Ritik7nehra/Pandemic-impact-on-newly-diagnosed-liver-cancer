select
    row_number() over (order by cancer_type) as cancer_key,
    cancer_type
from (select distinct Cancer_Type_Simple as cancer_type from {{ ref('int_referrals') }})
