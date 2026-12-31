-- Accepted claims dated inside the measurement period. Made-up records only.
select c.*
from {{ ref('sim_claim') }} as c
cross join {{ ref('sim_measurement_period') }} as m
where c.REJECT_CD is null
  and c.CLM_FROM_DT between m.start_dt and m.end_dt
