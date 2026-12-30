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
