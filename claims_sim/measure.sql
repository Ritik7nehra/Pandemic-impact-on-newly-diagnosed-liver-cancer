-- Screening for liver cancer in patients with hepatitis C cirrhosis, after CMS MIPS Quality ID 401
-- (2026). Written independently from the published specification; not certified or validated.
-- Only accepted claims dated inside the measurement period count.

CREATE VIEW period_claim AS
SELECT c.*
FROM claim AS c
CROSS JOIN measurement_period AS m
WHERE c.REJECT_CD IS NULL
  AND c.CLM_FROM_DT BETWEEN m.start_dt AND m.end_dt;

CREATE VIEW patient_status AS
WITH diagnosis AS (
    SELECT BENE_ID, ICD_DGNS_CD1 AS code FROM period_claim
    UNION ALL
    SELECT BENE_ID, ICD_DGNS_CD2 FROM period_claim
    UNION ALL
    SELECT BENE_ID, ICD_DGNS_CD3 FROM period_claim
),
condition AS (
    -- Both conditions recorded in the period, not necessarily on the same claim.
    SELECT d.BENE_ID
    FROM diagnosis AS d
    INNER JOIN value_set AS v ON v.code = d.code AND v.name IN ('hcv', 'cirrhosis')
    GROUP BY d.BENE_ID
    HAVING COUNT(DISTINCT v.name) = 2
),
adult_visit AS (
    SELECT DISTINCT p.BENE_ID
    FROM period_claim AS p
    INNER JOIN beneficiary AS b USING (BENE_ID)
    INNER JOIN value_set AS v ON v.name = 'visit' AND v.code = p.SIM_SERVICE
    WHERE p.CLM_FROM_DT >= date(b.BENE_BIRTH_DT, '+18 years')
),
evidence AS (
    SELECT
        BENE_ID,
        MAX(COALESCE(SIM_SERVICE IN (SELECT code FROM value_set WHERE name = 'imaging'), 0)) AS imaged,
        MAX(COALESCE(HCPCS_CD IN (SELECT code FROM value_set WHERE name = 'reported_met'), 0)) AS reported_met,
        MAX(COALESCE(HCPCS_CD IN (SELECT code FROM value_set WHERE name = 'reported_exception'), 0)) AS reported_exception,
        MAX(COALESCE(HCPCS_CD IN (SELECT code FROM value_set WHERE name = 'reported_not_met'), 0)) AS reported_not_met
    FROM period_claim
    GROUP BY BENE_ID
)
SELECT
    e.BENE_ID,
    -- The most favourable outcome wins when several are recorded, as the specification describes.
    CASE
        WHEN e.imaged OR e.reported_met THEN 'met'
        WHEN e.reported_exception THEN 'exception'
        WHEN e.reported_not_met THEN 'not_met'
        ELSE 'not_reported'
    END AS status,
    (e.reported_met AND NOT e.imaged) AS met_without_imaging_claim,
    (e.imaged AND (e.reported_exception OR e.reported_not_met)) AS imaging_contradicts_code
FROM evidence AS e
INNER JOIN condition USING (BENE_ID)
INNER JOIN adult_visit USING (BENE_ID);

CREATE VIEW measure_summary AS
WITH counts AS (
    SELECT
        COUNT(*) AS eligible,
        COALESCE(SUM(status = 'met'), 0) AS met,
        COALESCE(SUM(status = 'exception'), 0) AS exceptions,
        COALESCE(SUM(status = 'not_met'), 0) AS not_met,
        COALESCE(SUM(status = 'not_reported'), 0) AS not_reported,
        COALESCE(SUM(met_without_imaging_claim), 0) AS met_without_imaging_claim,
        COALESCE(SUM(imaging_contradicts_code), 0) AS imaging_contradicts_code
    FROM patient_status
)
SELECT
    *,
    100.0 * (met + exceptions + not_met) / NULLIF(eligible, 0) AS data_completeness_pct,
    -- Reported cases minus exceptions is the same as met plus not met.
    100.0 * met / NULLIF(met + not_met, 0) AS performance_pct
FROM counts;
