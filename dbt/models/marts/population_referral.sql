-- Each referral once under "All PLC" and once under its cancer type, so metrics can group by population.
{{ config(materialized='view') }}

with referrals as (
    select
        f.*,
        t.cancer_type,
        p.route,
        d.category as treatment_category
    from {{ ref('fct_referral') }} as f
    left join {{ ref('dim_cancer_type') }} as t using (cancer_key)
    left join {{ ref('dim_presentation') }} as p using (presentation_key)
    left join {{ ref('dim_treatment') }} as d using (treatment_key)
)

select 'All PLC' as population, * from referrals
union all
select cancer_type as population, * from referrals where cancer_type in ('HCC', 'ICC')
