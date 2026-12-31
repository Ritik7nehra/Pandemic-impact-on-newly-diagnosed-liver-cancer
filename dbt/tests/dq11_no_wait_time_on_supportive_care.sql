{{ config(severity='warn') }}
select Treatment_grps
from {{ ref('stg_referrals') }}
where Treatment_grps = 'Supportive care' and Time_MDM_1st_treatment is not null
