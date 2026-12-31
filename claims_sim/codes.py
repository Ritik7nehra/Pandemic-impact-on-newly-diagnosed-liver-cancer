"""Code sets used by the simulation.

Diagnoses are ICD-10-CM without the dot, as claim files store them. The three G codes are the
quality data codes named in the measure specification. Procedure codes for visits and imaging are
licensed (CPT), so they are replaced by the SIM_ placeholders below.
"""

HCV = ("B182", "B1920", "B1921")
CIRRHOSIS = ("K7030", "K7031", "K7460", "K7469")
UNRELATED_DIAGNOSES = ("I10", "E119", "K760")

REPORTED_MET = "G9455"
REPORTED_EXCEPTION = "G9456"
REPORTED_NOT_MET = "G9457"
QUALITY_CODES = (REPORTED_MET, REPORTED_EXCEPTION, REPORTED_NOT_MET)

VISIT = "SIM_OFFICE_VISIT"
ULTRASOUND = "SIM_US_ABDOMEN"
CT_CONTRAST = "SIM_CT_ABDOMEN_CONTRAST"
MRI_CONTRAST = "SIM_MRI_ABDOMEN_CONTRAST"
CT_NO_CONTRAST = "SIM_CT_ABDOMEN_NO_CONTRAST"
QUALITY_LINE = "SIM_QUALITY_CODE"
QUALIFYING_IMAGING = (ULTRASOUND, CT_CONTRAST, MRI_CONTRAST)

VALUE_SETS = {
    "hcv": HCV,
    "cirrhosis": CIRRHOSIS,
    "visit": (VISIT,),
    "imaging": QUALIFYING_IMAGING,
    "reported_met": (REPORTED_MET,),
    "reported_exception": (REPORTED_EXCEPTION,),
    "reported_not_met": (REPORTED_NOT_MET,),
}
