{{ config(severity='warn') }}
select Surveillance_programme
from {{ ref('stg_referrals') }}
where Surveillance_effectiveness is not null and Surveillance_programme <> 'Y'
