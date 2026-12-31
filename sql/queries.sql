-- Example queries. Each reproduces a metric ID; tests/test_sql.py checks they agree with Python.
-- HAVING COUNT(*) >= 5 applies small-cell suppression to grouped counts.

-- name: m01_referrals
SELECT c.cohort, t.cancer_type, COUNT(*) AS cases
FROM fact_referral f
JOIN dim_cohort c USING (cohort_key)
JOIN dim_cancer_type t USING (cancer_key)
GROUP BY c.cohort, t.cancer_type
HAVING COUNT(*) >= 5
ORDER BY t.cancer_type, c.cohort_key;

-- name: m02_symptomatic_pct
SELECT c.cohort, t.cancer_type,
       100.0 * SUM(p.route = 'Symptomatic') / COUNT(*) AS percent
FROM fact_referral f
JOIN dim_cohort c USING (cohort_key)
JOIN dim_cancer_type t USING (cancer_key)
JOIN dim_presentation p USING (presentation_key)
GROUP BY c.cohort, t.cancer_type
ORDER BY t.cancer_type, c.cohort_key;

-- name: m13_supportive_care_pct
SELECT c.cohort, t.cancer_type,
       100.0 * SUM(d.category = 'Supportive care') / COUNT(*) AS percent
FROM fact_referral f
JOIN dim_cohort c USING (cohort_key)
JOIN dim_cancer_type t USING (cancer_key)
JOIN dim_treatment d USING (treatment_key) -- inner join: treatment recorded
GROUP BY c.cohort, t.cancer_type
ORDER BY t.cancer_type, c.cohort_key;

-- name: m06_median_tumour_size
WITH ranked AS (
    SELECT cohort_key, cancer_key, tumour_size_mm,
           ROW_NUMBER() OVER (PARTITION BY cohort_key, cancer_key ORDER BY tumour_size_mm) AS position,
           COUNT(*) OVER (PARTITION BY cohort_key, cancer_key) AS total
    FROM fact_referral
    WHERE tumour_size_mm IS NOT NULL
)
SELECT c.cohort, t.cancer_type, AVG(tumour_size_mm) AS median_mm
FROM ranked
JOIN dim_cohort c USING (cohort_key)
JOIN dim_cancer_type t USING (cancer_key)
WHERE position IN ((total + 1) / 2, (total + 2) / 2)
GROUP BY c.cohort, t.cancer_type
ORDER BY t.cancer_type, c.cohort_key;

-- name: m17_nine_month_survival_pct
-- Valid only while nobody is censored before 9 months; the last column checks that.
SELECT c.cohort, t.cancer_type,
       100.0 * SUM(f.survival_months > 9 OR (f.died = 0 AND f.survival_months >= 9)) / COUNT(*) AS percent,
       SUM(f.died = 0 AND f.survival_months < 9) AS censored_before_horizon
FROM fact_referral f
JOIN dim_cohort c USING (cohort_key)
JOIN dim_cancer_type t USING (cancer_key)
GROUP BY c.cohort, t.cancer_type
ORDER BY t.cancer_type, c.cohort_key;

-- Analysis queries. They answer a question rather than reproduce a metric ID.

-- name: a01_monthly_referrals
-- Referrals by window month, with a running total and the change on the same month a year earlier.
-- A cohort with any month under 5 shows no running total, which would otherwise give that month away.
WITH monthly AS (
    SELECT cohort_key, window_month, COUNT(*) AS cases
    FROM fact_referral
    GROUP BY cohort_key, window_month
),
windowed AS (
    SELECT cohort_key, window_month, cases,
           SUM(cases) OVER (PARTITION BY cohort_key ORDER BY window_month) AS running_total,
           MIN(cases) OVER (PARTITION BY cohort_key) AS smallest_month,
           LAG(cases) OVER (PARTITION BY window_month ORDER BY cohort_key) AS year_before
    FROM monthly
)
SELECT c.cohort, w.window_month,
       CASE WHEN w.cases >= 5 THEN w.cases END AS cases,
       CASE WHEN w.smallest_month >= 5 THEN w.running_total END AS running_total,
       CASE WHEN w.cases >= 5 AND w.year_before >= 5 THEN w.cases - w.year_before END AS change_on_year_before
FROM windowed w
JOIN dim_cohort c USING (cohort_key)
ORDER BY c.cohort_key, w.window_month;

-- name: a02_treatment_ranking
-- First-line treatment categories ranked within each cohort, with complementary suppression.
WITH counted AS (
    SELECT f.cohort_key, COALESCE(d.category, 'Not recorded') AS category, COUNT(*) AS cases
    FROM fact_referral f
    LEFT JOIN dim_treatment d USING (treatment_key)
    GROUP BY f.cohort_key, COALESCE(d.category, 'Not recorded')
),
sized AS (
    SELECT cohort_key, category, cases,
           SUM(cases < 5) OVER (PARTITION BY cohort_key) AS small_cells,
           ROW_NUMBER() OVER (PARTITION BY cohort_key ORDER BY cases, category) AS from_smallest,
           SUM(cases) OVER (PARTITION BY cohort_key) AS cohort_total
    FROM counted
),
masked AS (
    -- A single hidden cell could be subtracted from the total, so the next smallest is hidden too.
    SELECT cohort_key, category, cases, cohort_total,
           cases < 5 OR (small_cells = 1 AND from_smallest = 2) AS suppressed
    FROM sized
),
ranked AS (
    SELECT cohort_key, category, cases, cohort_total, suppressed,
           RANK() OVER (PARTITION BY cohort_key ORDER BY CASE WHEN suppressed THEN 0 ELSE cases END DESC) AS position
    FROM masked
)
SELECT c.cohort, r.category,
       CASE WHEN NOT r.suppressed THEN r.position END AS position,
       CASE WHEN NOT r.suppressed THEN r.cases END AS cases,
       CASE WHEN NOT r.suppressed THEN 100.0 * r.cases / r.cohort_total END AS percent
FROM ranked r
JOIN dim_cohort c USING (cohort_key)
ORDER BY c.cohort_key, r.suppressed, CASE WHEN r.suppressed THEN 0 ELSE r.cases END DESC, r.category;

-- name: a03_change_by_cancer_type
-- Referrals before and during the pandemic for each cancer type.
WITH counted AS (
    SELECT cancer_key, cohort_key, COUNT(*) AS cases
    FROM fact_referral
    GROUP BY cancer_key, cohort_key
),
paired AS (
    SELECT cancer_key, cohort_key, cases,
           LAG(cases) OVER (PARTITION BY cancer_key ORDER BY cohort_key) AS previous
    FROM counted
)
SELECT t.cancer_type, p.previous AS pre_pandemic, p.cases AS pandemic,
       100.0 * (p.cases - p.previous) / p.previous AS percent_change
FROM paired p
JOIN dim_cancer_type t USING (cancer_key)
WHERE p.cohort_key = 2 AND p.cases >= 5 AND p.previous >= 5
ORDER BY t.cancer_type;
