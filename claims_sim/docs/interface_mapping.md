# Interface mapping

**Simulated, synthetic data, no access to CMS systems.**

Three pipe-delimited files go in. The journey adds `REJECT_CD` to each claim line and posts accepted lines to a ledger (`POSTING_ID`, `CLM_ID`, `AMOUNT`). Names beginning `SIM_` are inventions of this project; the others follow the style of CMS research files and have not been checked against a CMS data dictionary.

## Fields

| File | Field | Meaning | Used by |
|------|-------|---------|---------|
| beneficiary | `BENE_ID` | Beneficiary identifier | EH01, measure |
| beneficiary | `BENE_BIRTH_DT` | Date of birth | Age on visit date |
| beneficiary | `SEX_IDENT_CD` | Sex | Not used |
| beneficiary | `BENE_DEATH_DT` | Date of death | EH03 |
| beneficiary | `SIM_PARTB_START_DT`, `SIM_PARTB_END_DT` | Part B cover | EH02 |
| beneficiary | `SIM_MA_PLAN` | In a Medicare Advantage plan | EH02 |
| provider | `NPI`, `SIM_ENROL_START_DT`, `SIM_ENROL_END_DT` | Provider and enrolment dates | PE01 |
| claim | `CLM_ID` | Claim line identifier | CE01, ledger |
| claim | `BENE_ID` | Beneficiary | EH01, EH04, measure |
| claim | `PRF_PHYSN_NPI` | Performing provider | PE01, EH04 |
| claim | `CLM_FROM_DT`, `CLM_THRU_DT` | Service dates | CE01, CE02, PE01, EH02 to EH04, measurement period |
| claim | `ICD_DGNS_CD1` to `ICD_DGNS_CD3` | Diagnoses, without the dot | CE01 (first only), CE03, measure |
| claim | `SIM_SERVICE` | Placeholder for the procedure code | CE01, EH04, visit and imaging |
| claim | `HCPCS_CD` | Quality data code | EH04, measure |
| claim | `LINE_ALOWD_CHRG_AMT` | Allowed amount | CE01, CE04, ledger |

## Code sets

ICD-10-CM titles were checked against the US National Library of Medicine's Clinical Tables service on 30 December 2026.

| Measure element | Specification | Title | In the files |
|-----------------|---------------|-------|--------------|
| Chronic hepatitis C | B18.2 | Chronic viral hepatitis C | `B182` |
| Chronic hepatitis C | B19.20 | Unspecified viral hepatitis C without hepatic coma | `B1920` |
| Chronic hepatitis C | B19.21 | Unspecified viral hepatitis C with hepatic coma | `B1921` |
| Cirrhosis | K70.30 | Alcoholic cirrhosis of liver without ascites | `K7030` |
| Cirrhosis | K70.31 | Alcoholic cirrhosis of liver with ascites | `K7031` |
| Cirrhosis | K74.60 | Unspecified cirrhosis of liver | `K7460` |
| Cirrhosis | K74.69 | Other cirrhosis of liver | `K7469` |
| Visit | CPT office and telehealth visit codes | | `SIM_OFFICE_VISIT` |
| Imaging | Ultrasound, contrast CT, contrast MRI | | `SIM_US_ABDOMEN`, `SIM_CT_ABDOMEN_CONTRAST`, `SIM_MRI_ABDOMEN_CONTRAST` |
| Met | G9455 | | `HCPCS_CD` |
| Exception | G9456 | | `HCPCS_CD` |
| Not met | G9457 | | `HCPCS_CD` |
