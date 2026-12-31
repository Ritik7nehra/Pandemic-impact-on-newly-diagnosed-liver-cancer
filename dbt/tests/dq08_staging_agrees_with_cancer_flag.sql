{{ config(severity='warn') }}
select Cancer
from {{ ref('stg_referrals') }}
where (Cancer = 'Y' and (ICC_TNM_Stage is not null or (HCC_TNM_Stage is null and HCC_BCLC_Stage is null)))
   or (Cancer = 'N' and (HCC_TNM_Stage is not null or HCC_BCLC_Stage is not null or ICC_TNM_Stage is null))
