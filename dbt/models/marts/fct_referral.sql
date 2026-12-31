-- One row per referral. referral_key is the row number in the source file, not a patient identifier.
select
    r.record_number as referral_key,
    c.cohort_key,
    t.cancer_key,
    p.presentation_key,
    d.treatment_key, -- NULL when not recorded
    cast(r.Month as integer) as window_month,
    r.Age as age_years,
    r.Age_Group as age_group,
    r.Gender as gender,
    r.PS as performance_status,
    r.Size as tumour_size_mm,
    case
        when r.Cancer_Type_Simple = 'HCC' and r.HCC_BCLC_Stage is not null then r.HCC_BCLC_Stage in ('C', 'D')
        when r.Cancer_Type_Simple = 'ICC' and r.ICC_TNM_Stage is not null then r.ICC_TNM_Stage = 'IV'
    end as advanced_stage,
    case r.Bleed when 'Y' then true when 'N' then false end as bleed,
    case r.Cirrhosis when 'Y' then true when 'N' then false end as cirrhosis,
    case
        when r.Surveillance_programme = 'Y' and r.Surveillance_effectiveness is not null
            then r.Surveillance_effectiveness = 'Consistent'
    end as consistent_surveillance,
    case
        when r.Treatment_grps <> 'Supportive care' and r.Time_MDM_1st_treatment >= 0 then r.Time_MDM_1st_treatment
    end as months_to_treatment,
    r.Survival_Months as survival_months,
    r.Death_Flag as died
from {{ ref('int_referrals') }} as r
left join {{ ref('dim_cohort') }} as c on r.Cohort = c.cohort
left join {{ ref('dim_cancer_type') }} as t on r.Cancer_Type_Simple = t.cancer_type
left join {{ ref('dim_presentation') }} as p on r.Mode_Presentation = p.route
left join {{ ref('dim_treatment') }} as d on r.Treatment_grps = d.treatment
