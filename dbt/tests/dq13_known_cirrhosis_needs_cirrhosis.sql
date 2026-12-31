{{ config(severity='warn') }}
select Prev_known_cirrhosis
from {{ ref('stg_referrals') }}
where Prev_known_cirrhosis = 'Y' and Cirrhosis is distinct from 'Y'
