"""Column contract for the source file and the derived fields.

This is the single source for validation and for `data_dictionary.csv`.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

YES_NO = ("Y", "N")


@dataclass(frozen=True)
class Field:
    name: str
    kind: str  # "category", "integer" or "number"
    description: str
    allowed: tuple = ()
    low: float | None = None
    high: float | None = None
    required_value: bool = False  # True when a missing value is an error
    derived_from: tuple[str, ...] = ()


RAW_FIELDS: tuple[Field, ...] = (
    Field("Cancer", "category", "Y = HCC, N = ICC. Inferred: counts per cohort equal the published HCC and ICC totals.", YES_NO, required_value=True),
    Field("Year", "category", "Source cohort label.", ("Prepandemic", "Pre-pandemic", "Pandemic"), required_value=True),
    Field("Month", "integer", "Month of the study window, 1 = March. Inferred from follow-up length and the census date.", low=1, high=12, required_value=True),
    Field("Bleed", "category", "Spontaneous tumour haemorrhage.", YES_NO),
    Field("Mode_Presentation", "category", "Route by which the cancer came to light.", ("Surveillance", "Incidental", "Symptomatic"), required_value=True),
    Field("Age", "integer", "Age in years.", low=18, high=110, required_value=True),
    Field("Gender", "category", "Gender as recorded in the source.", ("M", "F"), required_value=True),
    Field("Etiology", "category", "Underlying liver disease. Not recorded for ICC.", ("NAFLD", "ARLD", "No established CLD", "HCV", "HH", "PBC/AIH", "HBV", "Other")),
    Field("Cirrhosis", "category", "Underlying cirrhosis. Not recorded for ICC.", YES_NO),
    Field("Size", "number", "Tumour diameter in millimetres.", low=1, high=400),
    Field("HCC_TNM_Stage", "category", "HCC TNM stage.", ("I", "II", "IIIA+IIIB", "IV")),
    Field("HCC_BCLC_Stage", "category", "HCC Barcelona Clinic Liver Cancer stage.", ("0", "A", "B", "C", "D")),
    Field("ICC_TNM_Stage", "category", "Intrahepatic cholangiocarcinoma TNM stage.", ("I", "II", "III", "IV")),
    Field("Treatment_grps", "category", "First-line treatment.", ("OLTx", "Resection", "Ablation", "TACE", "SIRT", "Medical", "Supportive care")),
    Field("Survival_fromMDM", "number", "Months from first MDT discussion (taken as diagnosis) to death or census (29 Nov 2021).", low=0, high=34, required_value=True),
    Field("Alive_Dead", "category", "Vital status at census.", ("Alive", "Dead"), required_value=True),
    Field("Type_of_incidental_finding", "category", "Care setting of an incidental finding.", ("Primary care-routine", "Primary care-acute", "Secondary care-routine", "Secondary care-acute")),
    Field("Surveillance_programme", "category", "In a formal surveillance programme.", YES_NO),
    Field("Surveillance_effectiveness", "category", "Adherence in the previous year (consistent = 6-monthly ultrasound).", ("Consistent", "Inconsistent", "Missed")),
    Field("Mode_of_surveillance_detection", "category", "Test that made the incident finding.", ("US", "AFP alone", "CT/MRI")),
    Field("Time_diagnosis_1st_Tx", "number", "Diagnosis to first treatment. Units appear to be months (not confirmed).", low=0, high=24),
    Field("Date_incident_surveillance_scan", "category", "Y/N flag in the source. Meaning not documented.", YES_NO),
    Field("PS", "integer", "Performance status (0 = fully active to 4).", low=0, high=4),
    Field("Time_MDM_1st_treatment", "number", "Months from MDT discussion to first treatment.", low=0, high=24),
    Field("Time_decisiontotreat_1st_treatment", "number", "Decision to treat to first treatment. Units appear to be months.", low=0, high=24),
    Field("Prev_known_cirrhosis", "category", "Cirrhosis known before the cancer diagnosis.", YES_NO),
    Field("Months_from_last_surveillance", "number", "Months since the previous surveillance test.", low=0, high=240),
)

DERIVED_FIELDS: tuple[Field, ...] = (
    Field("Cohort", "category", "Pre-pandemic (Mar 2019-Feb 2020) or Pandemic (Mar 2020-Feb 2021).", derived_from=("Year",)),
    Field("Cohort_Order", "integer", "Sort order for Cohort.", derived_from=("Year",)),
    Field("Month_Name", "category", "Calendar month abbreviation of the window month.", derived_from=("Month",)),
    Field("Month_Order", "integer", "Position in the study window, 1 = March.", derived_from=("Month",)),
    Field("Cancer_Type", "category", "HCC or ICC, from the Cancer flag.", derived_from=("Cancer",)),
    Field("Cancer_Type_Simple", "category", "HCC, ICC or Review.", derived_from=("Cancer",)),
    Field("Staging_Check", "category", "Whether recorded staging fields agree with the cancer type.", derived_from=("Cancer", "HCC_TNM_Stage", "HCC_BCLC_Stage", "ICC_TNM_Stage")),
    Field("Treatment_Category", "category", "Curative intent (OLTx, resection, ablation), locoregional (TACE, SIRT), systemic, supportive, not recorded.", derived_from=("Treatment_grps",)),
    Field("Stage_Group", "category", "BCLC stage for HCC, TNM stage for ICC.", derived_from=("Cancer", "HCC_BCLC_Stage", "ICC_TNM_Stage")),
    Field("Age_Group", "category", "<50, 50-59, 60-69, 70-79, 80+.", derived_from=("Age",)),
    Field("Tumour_Size_Group", "category", "<20, 20-49, 50-99, 100+ mm.", derived_from=("Size",)),
    Field("Alive_Flag", "integer", "1 if alive at census.", derived_from=("Alive_Dead",)),
    Field("Death_Flag", "integer", "1 if died before census.", derived_from=("Alive_Dead",)),
    Field("Survival_Months", "number", "Survival_fromMDM with negative values set to 0.", derived_from=("Survival_fromMDM",)),
    Field("Presentation_Context", "category", "Mode_Presentation with missing shown as Unknown.", derived_from=("Mode_Presentation",)),
    Field("Has_Cirrhosis", "category", "Readable cirrhosis status.", derived_from=("Cirrhosis",)),
    Field("Has_Bleed", "category", "Readable haemorrhage status.", derived_from=("Bleed",)),
    Field("Known_Cirrhosis_Before", "category", "Readable prior-cirrhosis status. HCC only: the source marks every ICC record yes.", derived_from=("Prev_known_cirrhosis",)),
    Field("Diagnosis_to_Treatment_Flag", "category", "Review flag for negative or over-12 intervals.", derived_from=("Time_diagnosis_1st_Tx",)),
)

FIELDS_BY_NAME = {f.name: f for f in RAW_FIELDS + DERIVED_FIELDS}


def data_dictionary() -> pd.DataFrame:
    rows = []
    for layer, fields in (("source", RAW_FIELDS), ("derived", DERIVED_FIELDS)):
        for f in fields:
            if f.allowed:
                values = " | ".join(f.allowed)
            elif f.low is not None:
                values = f"{f.low:g} to {f.high:g}"
            else:
                values = ""
            rows.append(
                {
                    "column": f.name,
                    "layer": layer,
                    "type": f.kind,
                    "expected_values": values,
                    "derived_from": " | ".join(f.derived_from),
                    "description": f.description,
                }
            )
    return pd.DataFrame(rows)
