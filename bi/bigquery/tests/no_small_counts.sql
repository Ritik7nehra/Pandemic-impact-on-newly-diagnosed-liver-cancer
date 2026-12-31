-- No count from 1 to 4 reaches the cloud, and a hidden row carries no value.
select metric_id, population, cohort
from {{ ref('fact_value') }}
where numerator between 1 and 4
   or (denominator - numerator) between 1 and 4
   or (hidden and (value is not null or numerator is not null))
