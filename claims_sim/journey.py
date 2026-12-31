"""A simulated claim journey: provider check, claim edits, eligibility and history, ledger.

Each step stands in for the kind of job a Medicare system does. The rules are invented for this
exercise and are far simpler than any real system's.
"""
from __future__ import annotations

import re

import pandas as pd

from claims_sim import PROCESSING_DATE
from claims_sim.generate import Extract

STEPS = (
    ("Provider enrolment check", "PECOS", ("PE01",)),
    ("Professional claim edits", "MCS", ("CE01", "CE02", "CE03", "CE04")),
    ("Eligibility and history check", "CWF", ("EH01", "EH02", "EH03", "EH04")),
)
REASONS = {
    "PE01": "Billing provider unknown or not enrolled on the service date",
    "CE01": "Required field missing",
    "CE02": "Service dates out of order or in the future",
    "CE03": "Diagnosis code badly formed",
    "CE04": "Negative allowed amount",
    "EH01": "Beneficiary not found",
    "EH02": "Not covered by Part B fee-for-service on the service date",
    "EH03": "Service date after date of death",
    "EH04": "Duplicate of an accepted claim",
}
REQUIRED = ("CLM_ID", "BENE_ID", "PRF_PHYSN_NPI", "CLM_FROM_DT", "CLM_THRU_DT", "ICD_DGNS_CD1", "SIM_SERVICE", "LINE_ALOWD_CHRG_AMT")
DIAGNOSIS_FIELDS = ("ICD_DGNS_CD1", "ICD_DGNS_CD2", "ICD_DGNS_CD3")
ICD10_WITHOUT_DOT = re.compile(r"[A-Z][0-9][0-9A-Z]{1,5}")


def _outside(day: str, start: str, end) -> bool:
    return day < start or (pd.notna(end) and day > end)


def _first_reason(claim: dict, providers: dict, beneficiaries: dict, accepted: set) -> str | None:
    provider = providers.get(claim["PRF_PHYSN_NPI"])
    service_day = claim["CLM_FROM_DT"]
    if provider is None or (pd.notna(service_day) and _outside(service_day, provider["SIM_ENROL_START_DT"], provider["SIM_ENROL_END_DT"])):
        return "PE01"

    if any(pd.isna(claim[field]) for field in REQUIRED):
        return "CE01"
    if claim["CLM_THRU_DT"] < service_day or claim["CLM_THRU_DT"] > PROCESSING_DATE.isoformat():
        return "CE02"
    if any(pd.notna(claim[field]) and not ICD10_WITHOUT_DOT.fullmatch(claim[field]) for field in DIAGNOSIS_FIELDS):
        return "CE03"
    if claim["LINE_ALOWD_CHRG_AMT"] < 0:
        return "CE04"

    person = beneficiaries.get(claim["BENE_ID"])
    if person is None:
        return "EH01"
    if person["SIM_MA_PLAN"] == "Y" or _outside(service_day, person["SIM_PARTB_START_DT"], person["SIM_PARTB_END_DT"]):
        return "EH02"
    if pd.notna(person["BENE_DEATH_DT"]) and service_day > person["BENE_DEATH_DT"]:
        return "EH03"
    if _history_key(claim) in accepted:
        return "EH04"
    return None


def _history_key(claim: dict) -> tuple:
    return tuple(None if pd.isna(claim[f]) else claim[f] for f in ("BENE_ID", "PRF_PHYSN_NPI", "CLM_FROM_DT", "SIM_SERVICE", "HCPCS_CD"))


def adjudicate(extract: Extract) -> pd.DataFrame:
    """Claims with REJECT_CD set to the first rule each one fails, or left empty if accepted."""
    providers = {row["NPI"]: row for row in extract.provider.to_dict("records")}
    beneficiaries = {row["BENE_ID"]: row for row in extract.beneficiary.to_dict("records")}
    accepted: set = set()
    reasons = []
    for claim in extract.claim.to_dict("records"):
        reason = _first_reason(claim, providers, beneficiaries, accepted)
        if reason is None:
            accepted.add(_history_key(claim))
        reasons.append(reason)
    return extract.claim.assign(REJECT_CD=pd.Series(reasons, index=extract.claim.index, dtype="object"))


def post_to_ledger(adjudicated: pd.DataFrame) -> pd.DataFrame:
    """One posting per accepted claim line. Amounts are invented; there is no fee schedule."""
    accepted = adjudicated[adjudicated["REJECT_CD"].isna()]
    return pd.DataFrame(
        {"POSTING_ID": range(1, len(accepted) + 1), "CLM_ID": accepted["CLM_ID"].to_numpy(), "AMOUNT": accepted["LINE_ALOWD_CHRG_AMT"].to_numpy()}
    )


def reconcile(adjudicated: pd.DataFrame, ledger: pd.DataFrame) -> dict:
    """Every submitted claim and every unit of money is either posted or held with a reason."""
    rejected = adjudicated[adjudicated["REJECT_CD"].notna()]
    cents = lambda values: int((values.fillna(0) * 100).round().sum())  # noqa: E731
    result = {
        "submitted": len(adjudicated),
        "posted": len(ledger),
        "rejected": len(rejected),
        "submitted_cents": cents(adjudicated["LINE_ALOWD_CHRG_AMT"]),
        "posted_cents": cents(ledger["AMOUNT"]),
        "rejected_cents": cents(rejected["LINE_ALOWD_CHRG_AMT"]),
    }
    result["balanced"] = (
        result["submitted"] == result["posted"] + result["rejected"]
        and result["submitted_cents"] == result["posted_cents"] + result["rejected_cents"]
        and set(ledger["CLM_ID"]) == set(adjudicated.loc[adjudicated["REJECT_CD"].isna(), "CLM_ID"])
    )
    return result
