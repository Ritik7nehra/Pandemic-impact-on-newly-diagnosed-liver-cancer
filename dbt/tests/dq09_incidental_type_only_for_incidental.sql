{{ config(severity='warn') }}
select Mode_Presentation
from {{ ref('stg_referrals') }}
where Type_of_incidental_finding is not null and Mode_Presentation <> 'Incidental'
