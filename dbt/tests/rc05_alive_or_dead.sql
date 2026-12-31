select Alive_Flag, Death_Flag
from {{ ref('int_referrals') }}
where Alive_Flag + Death_Flag <> 1
