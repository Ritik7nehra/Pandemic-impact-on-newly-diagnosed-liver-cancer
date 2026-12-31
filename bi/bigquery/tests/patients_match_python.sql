-- Every patient gets the same result here as from the Python measure, in both directions.
select coalesce(m.BENE_ID, e.BENE_ID) as BENE_ID
from {{ ref('sim_measure_patient') }} as m
full outer join {{ ref('sim_expected_patient') }} as e on e.BENE_ID = m.BENE_ID
where m.BENE_ID is null
   or e.BENE_ID is null
   or m.status <> e.status
   or m.met_without_imaging_claim <> e.met_without_imaging_claim
   or m.imaging_contradicts_code <> e.imaging_contradicts_code
