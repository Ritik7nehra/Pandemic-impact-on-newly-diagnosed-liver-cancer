select *
from (
    values
    (1, 'Pre-pandemic', date '2019-03-01', date '2020-02-29'),
    (2, 'Pandemic', date '2020-03-01', date '2021-02-28')
) as cohorts (cohort_key, cohort, window_start, window_end)
