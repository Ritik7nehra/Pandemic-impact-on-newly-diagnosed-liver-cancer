-- The star joined back into one table for a BI tool. Aggregates, with small counts already hidden.
select
    f.metric_id,
    m.metric_name,
    m.unit,
    f.population,
    p.population_name,
    f.cohort,
    c.sort_order as cohort_order,
    f.value,
    f.ci_low,
    f.ci_high,
    f.numerator,
    f.denominator,
    f.hidden
from {{ ref('fact_value') }} as f
inner join {{ ref('dim_metric') }} as m on m.metric_id = f.metric_id
inner join {{ ref('dim_population') }} as p on p.population = f.population
inner join {{ ref('dim_cohort') }} as c on c.cohort = f.cohort
