select
    row_number() over (order by route) as presentation_key,
    route
from (select distinct Mode_Presentation as route from {{ ref('int_referrals') }} where Mode_Presentation is not null)
