-- Derived fields, mirroring plc.transform.prepare_dataframe. tests/test_dbt.py compares them row by row.
-- The dependency on the codebook makes a failed category check stop this model and everything after it.
-- depends_on: {{ ref('stg_codebook') }}

with labelled as (
    select
        *,
        case Cancer when 'Y' then 'HCC' when 'N' then 'ICC' end as cancer_label,
        case Year when 'Prepandemic' then 'Pre-pandemic' when 'Pre-pandemic' then 'Pre-pandemic' when 'Pandemic' then 'Pandemic' end as cohort_label
    from {{ ref('stg_referrals') }}
)

select
    * exclude (cancer_label, cohort_label),
    coalesce(cohort_label, 'Unassigned') as Cohort,
    case cohort_label when 'Pre-pandemic' then 1 when 'Pandemic' then 2 else 99 end as Cohort_Order,
    case
        when Month in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12)
            then ['Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'Jan', 'Feb'][cast(Month as integer)]
        else 'Unknown'
    end as Month_Name,
    Month as Month_Order,
    coalesce(cancer_label, 'Review: cancer flag missing') as Cancer_Type,
    coalesce(cancer_label, 'Review') as Cancer_Type_Simple,
    case
        when cancer_label = 'HCC' and (HCC_TNM_Stage is not null or HCC_BCLC_Stage is not null) and ICC_TNM_Stage is null then 'Consistent'
        when cancer_label = 'ICC' and ICC_TNM_Stage is not null and HCC_TNM_Stage is null and HCC_BCLC_Stage is null then 'Consistent'
        else 'Review staging'
    end as Staging_Check,
    case
        when Treatment_grps is null then 'Not recorded'
        when Treatment_grps in ('OLTx', 'Resection', 'Ablation') then 'Curative intent'
        when Treatment_grps in ('TACE', 'SIRT') then 'Locoregional therapy'
        when Treatment_grps = 'Medical' then 'Systemic medical therapy'
        when Treatment_grps = 'Supportive care' then 'Supportive care'
        else 'Other / review'
    end as Treatment_Category,
    case
        when cancer_label = 'HCC' then coalesce('HCC BCLC ' || HCC_BCLC_Stage, 'HCC stage not recorded')
        when cancer_label = 'ICC' then coalesce('ICC TNM ' || ICC_TNM_Stage, 'ICC stage not recorded')
        else 'Review'
    end as Stage_Group,
    case
        when Age is null then 'Unknown' when Age < 50 then '<50' when Age < 60 then '50-59'
        when Age < 70 then '60-69' when Age < 80 then '70-79' else '80+'
    end as Age_Group,
    case
        when Size is null then 'Unknown' when Size < 20 then '<20 mm' when Size < 50 then '20-49 mm'
        when Size < 100 then '50-99 mm' else '100+ mm'
    end as Tumour_Size_Group,
    case when Alive_Dead = 'Alive' then 1 else 0 end as Alive_Flag,
    case when Alive_Dead = 'Dead' then 1 else 0 end as Death_Flag,
    -- greatest() ignores NULL, so a missing time has to be kept missing explicitly.
    case when Survival_fromMDM is not null then greatest(Survival_fromMDM, 0) end as Survival_Months,
    coalesce(Mode_Presentation, 'Unknown') as Presentation_Context,
    case Cirrhosis when 'Y' then 'Cirrhosis' when 'N' then 'No cirrhosis' else 'Not recorded' end as Has_Cirrhosis,
    case Bleed when 'Y' then 'Bleed' when 'N' then 'No bleed' else 'Not recorded' end as Has_Bleed,
    -- The source marks every ICC record as previously known cirrhosis, so the label is HCC only.
    case
        when cancer_label = 'ICC' then 'Not recorded'
        when Prev_known_cirrhosis = 'Y' then 'Known'
        when Prev_known_cirrhosis = 'N' then 'Not known'
        else 'Not recorded'
    end as Known_Cirrhosis_Before,
    case
        when Time_diagnosis_1st_Tx is null then 'Missing'
        when Time_diagnosis_1st_Tx < 0 then 'Negative interval - review'
        when Time_diagnosis_1st_Tx > 12 then '>12 months - review'
        else 'Plausible'
    end as Diagnosis_to_Treatment_Flag
from labelled
