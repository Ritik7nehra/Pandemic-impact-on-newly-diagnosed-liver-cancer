"""Study constants. Cohort windows and census date are from Geh et al. 2022, Methods."""
from __future__ import annotations

from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_PATH = ROOT / "covid-liver.csv"
CLEAN_PATH = ROOT / "covid_liver_clean.csv"

PRE = "Pre-pandemic"
PAN = "Pandemic"
COHORTS = (PRE, PAN)
COHORT_WINDOWS = {
    PRE: (date(2019, 3, 1), date(2020, 2, 29)),
    PAN: (date(2020, 3, 1), date(2021, 2, 28)),
}
CENSUS_DATE = date(2021, 11, 29)

# The source `Month` field counts from the start of the study window: 1 = March.
WINDOW_MONTHS = ("Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb")
WINDOW_QUARTERS = ("Mar-May", "Jun-Aug", "Sep-Nov", "Dec-Feb")  # three window months each

CANCER_TYPES = ("HCC", "ICC")
POPULATIONS = ("All PLC", "HCC", "ICC")
TREATMENT_CATEGORIES = (
    "Curative intent",
    "Locoregional therapy",
    "Systemic medical therapy",
    "Supportive care",
    "Not recorded",
    "Other / review",
)

SMALL_CELL = 5  # counts from 1 to SMALL_CELL - 1 are suppressed in outputs
MIN_GROUP = 20  # the dashboard shows nothing for a filtered selection smaller than this
SEED = 20200301
