-- One row per eligible patient: claims_sim/measure.sql (after CMS MIPS Quality ID 401), rewritten
-- to run on both DuckDB and BigQuery. Not certified or validated.
with diagnosis as (
    select BENE_ID, ICD_DGNS_CD1 as code from {{ ref('sim_period_claim') }}
    union all
    select BENE_ID, ICD_DGNS_CD2 as code from {{ ref('sim_period_claim') }}
    union all
    select BENE_ID, ICD_DGNS_CD3 as code from {{ ref('sim_period_claim') }}
),

has_condition as (
    -- Both conditions recorded in the period, not necessarily on the same claim.
    select d.BENE_ID
    from diagnosis as d
    inner join {{ ref('sim_value_set') }} as v on v.code = d.code and v.name in ('hcv', 'cirrhosis')
    group by d.BENE_ID
    having count(distinct v.name) = 2
),

adult_visit as (
    select distinct p.BENE_ID
    from {{ ref('sim_period_claim') }} as p
    inner join {{ ref('sim_beneficiary') }} as b on b.BENE_ID = p.BENE_ID
    inner join {{ ref('sim_value_set') }} as v on v.name = 'visit' and v.code = p.SIM_SERVICE
    where p.CLM_FROM_DT >= cast({{ dbt.dateadd('year', 18, 'b.BENE_BIRTH_DT') }} as date)
),

evidence as (
    select
        p.BENE_ID,
        max(case when s.name = 'imaging' then 1 else 0 end) as imaged,
        max(case when h.name = 'reported_met' then 1 else 0 end) as reported_met,
        max(case when h.name = 'reported_exception' then 1 else 0 end) as reported_exception,
        max(case when h.name = 'reported_not_met' then 1 else 0 end) as reported_not_met
    from {{ ref('sim_period_claim') }} as p
    left join {{ ref('sim_value_set') }} as s on s.code = p.SIM_SERVICE and s.name = 'imaging'
    left join {{ ref('sim_value_set') }} as h on h.code = p.HCPCS_CD and h.name in ('reported_met', 'reported_exception', 'reported_not_met')
    group by p.BENE_ID
)

select
    e.BENE_ID,
    -- The most favourable outcome wins when several are recorded, as the specification describes.
    case
        when e.imaged = 1 or e.reported_met = 1 then 'met'
        when e.reported_exception = 1 then 'exception'
        when e.reported_not_met = 1 then 'not_met'
        else 'not_reported'
    end as status,
    (e.reported_met = 1 and e.imaged = 0) as met_without_imaging_claim,
    (e.imaged = 1 and (e.reported_exception = 1 or e.reported_not_met = 1)) as imaging_contradicts_code
from evidence as e
inner join has_condition as h on h.BENE_ID = e.BENE_ID
inner join adult_visit as a on a.BENE_ID = e.BENE_ID
