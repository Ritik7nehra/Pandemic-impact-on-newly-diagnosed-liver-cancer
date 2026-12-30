-- Star schema for local analysis. Built by `python -m plc.mart` into build/plc.db (not committed).
-- The fact table is row-level: treat the database file as sensitive.

CREATE TABLE dim_cohort (
    cohort_key INTEGER PRIMARY KEY,
    cohort TEXT NOT NULL UNIQUE,
    window_start TEXT NOT NULL,
    window_end TEXT NOT NULL
);

CREATE TABLE dim_cancer_type (
    cancer_key INTEGER PRIMARY KEY,
    cancer_type TEXT NOT NULL UNIQUE
);

CREATE TABLE dim_presentation (
    presentation_key INTEGER PRIMARY KEY,
    route TEXT NOT NULL UNIQUE
);

CREATE TABLE dim_treatment (
    treatment_key INTEGER PRIMARY KEY,
    treatment TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL
);

CREATE TABLE fact_referral (
    referral_key INTEGER PRIMARY KEY, -- surrogate row number, not a patient identifier
    cohort_key INTEGER NOT NULL REFERENCES dim_cohort,
    cancer_key INTEGER NOT NULL REFERENCES dim_cancer_type,
    presentation_key INTEGER NOT NULL REFERENCES dim_presentation,
    treatment_key INTEGER REFERENCES dim_treatment, -- NULL when not recorded
    window_month INTEGER NOT NULL CHECK (window_month BETWEEN 1 AND 12),
    age_group TEXT NOT NULL,
    tumour_size_mm REAL,
    survival_months REAL NOT NULL CHECK (survival_months >= 0),
    died INTEGER NOT NULL CHECK (died IN (0, 1))
);
