"""Fabricated enrolment, provider and claim records.

Field names follow the style of CMS research files but are illustrative: they have not been checked
against a CMS data dictionary. Fields starting SIM_ are inventions of this project. Every
probability is made up.

    python -m claims_sim.generate --output build/claims_sim
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from claims_sim import BANNER, PERIOD_END, PERIOD_START, SEED, codes

BENEFICIARY_COLUMNS = ["BENE_ID", "BENE_BIRTH_DT", "SEX_IDENT_CD", "BENE_DEATH_DT", "SIM_PARTB_START_DT", "SIM_PARTB_END_DT", "SIM_MA_PLAN"]
PROVIDER_COLUMNS = ["NPI", "SIM_ENROL_START_DT", "SIM_ENROL_END_DT"]
CLAIM_COLUMNS = [
    "CLM_ID", "BENE_ID", "PRF_PHYSN_NPI", "CLM_FROM_DT", "CLM_THRU_DT",
    "ICD_DGNS_CD1", "ICD_DGNS_CD2", "ICD_DGNS_CD3", "SIM_SERVICE", "HCPCS_CD", "LINE_ALOWD_CHRG_AMT",
]
DEFAULT_PROVIDER = "SIM-P001"


@dataclass(frozen=True)
class Extract:
    beneficiary: pd.DataFrame
    provider: pd.DataFrame
    claim: pd.DataFrame


class Builder:
    """Collects records; used by the random generator and by the named test patients."""

    def __init__(self) -> None:
        self.beneficiaries: list[dict] = []
        self.providers: list[dict] = []
        self.claims: list[dict] = []
        self.provider(DEFAULT_PROVIDER)

    def provider(self, npi: str, start: str = "2020-01-01", end: str | None = None) -> str:
        self.providers.append({"NPI": npi, "SIM_ENROL_START_DT": start, "SIM_ENROL_END_DT": end})
        return npi

    def patient(self, key: str | None = None, birth: str = "1960-06-15", sex: str = "1", death: str | None = None,
                partb_start: str = "2020-01-01", partb_end: str | None = None, ma: str = "N") -> str:
        key = key or f"SIM-B{len(self.beneficiaries) + 1:06d}"
        self.beneficiaries.append(dict(zip(BENEFICIARY_COLUMNS, (key, birth, sex, death, partb_start, partb_end, ma), strict=True)))
        return key

    def claim(self, bene: str, on: str, service: str = codes.VISIT, dx: tuple[str, ...] = ("I10",), hcpcs: str | None = None,
              provider: str = DEFAULT_PROVIDER, amount: float = 100.0, thru: str | None = None) -> None:
        diagnoses = (list(dx) + [None, None, None])[:3]
        self.claims.append(dict(zip(
            CLAIM_COLUMNS,
            (f"SIM-C{len(self.claims) + 1:07d}", bene, provider, on, thru or on, *diagnoses, service, hcpcs, amount),
            strict=True,
        )))

    def report(self, bene: str, on: str, code: str, **kwargs) -> None:
        self.claim(bene, on, codes.QUALITY_LINE, hcpcs=code, amount=0.0, **kwargs)

    def eligible(self, on: str = "2026-03-02", **patient) -> str:
        """A patient with hepatitis C and cirrhosis recorded at a visit."""
        bene = self.patient(**patient)
        self.claim(bene, on, dx=("B182", "K7460"))
        return bene

    def extract(self) -> Extract:
        return Extract(
            pd.DataFrame(self.beneficiaries, columns=BENEFICIARY_COLUMNS),
            pd.DataFrame(self.providers, columns=PROVIDER_COLUMNS),
            pd.DataFrame(self.claims, columns=CLAIM_COLUMNS),
        )


def generate(beneficiaries: int = 800, seed: int = SEED) -> Extract:
    rng = np.random.default_rng(seed)
    builder = Builder()
    providers = [DEFAULT_PROVIDER] + [builder.provider(f"SIM-P{number:03d}") for number in range(2, 11)]
    providers.append(builder.provider("SIM-P011", end="2026-06-30"))  # leaves part way through the period
    providers.append(builder.provider("SIM-P012", start="2027-01-01"))  # not yet enrolled

    def chance(probability: float) -> bool:
        return bool(rng.random() < probability)

    def day(first: date = PERIOD_START, last: date = PERIOD_END) -> str:
        return (first + timedelta(days=int(rng.integers((last - first).days + 1)))).isoformat()

    def npi() -> str:
        # The two providers with enrolment gaps bill rarely.
        return str(rng.choice(providers[:10])) if chance(0.97) else str(rng.choice(providers[10:]))

    for _ in range(beneficiaries):
        bene = builder.patient(
            birth=day(date(1940, 1, 1), date(2010, 12, 31)),
            sex=str(rng.choice(["1", "2"])),
            death=day(date(2026, 4, 1)) if chance(0.03) else None,
            partb_start=day(date(2026, 2, 1), date(2026, 9, 1)) if chance(0.03) else "2020-01-01",
            ma="Y" if chance(0.05) else "N",
        )
        hcv, cirrhosis = chance(0.6), chance(0.6)
        diagnoses = tuple(
            ([str(rng.choice(codes.HCV))] if hcv else []) + ([str(rng.choice(codes.CIRRHOSIS))] if cirrhosis else [])
        ) or (str(rng.choice(codes.UNRELATED_DIAGNOSES)),)
        if chance(0.93):
            builder.claim(bene, day(), dx=diagnoses, provider=npi(), amount=round(float(rng.uniform(60, 220)), 2))
        if not (hcv and cirrhosis):
            continue
        imaged = chance(0.62)
        if imaged:
            service = str(rng.choice(codes.QUALIFYING_IMAGING, p=[0.8, 0.12, 0.08]))
            builder.claim(bene, day(), service, dx=diagnoses, provider=npi(), amount=round(float(rng.uniform(90, 700)), 2))
        elif chance(0.15):
            builder.claim(bene, day(), codes.CT_NO_CONTRAST, dx=diagnoses, provider=npi(), amount=180.0)
        if imaged and chance(0.7):
            builder.report(bene, day(), codes.REPORTED_NOT_MET if chance(0.04) else codes.REPORTED_MET, dx=diagnoses, provider=npi())
        elif not imaged and chance(0.7):
            code = str(rng.choice(codes.QUALITY_CODES, p=[0.1, 0.35, 0.55]))
            builder.report(bene, day(), code, dx=diagnoses, provider=npi())

    # A few faults for the edits to catch.
    for claim in list(builder.claims):
        if chance(0.008):
            claim["CLM_THRU_DT"] = "2025-12-31"
        elif chance(0.008):
            claim["ICD_DGNS_CD1"] = "B18.2"  # a dot where the file format has none
        elif chance(0.012):
            builder.claims.append({**claim, "CLM_ID": f"SIM-C{len(builder.claims) + 1:07d}"})
    return builder.extract()


def main() -> None:
    parser = argparse.ArgumentParser(description="Write fabricated, pipe-delimited claim files.")
    parser.add_argument("--beneficiaries", type=int, default=800)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--output", type=Path, default=Path("build") / "claims_sim")
    args = parser.parse_args()
    extract = generate(args.beneficiaries, args.seed)
    args.output.mkdir(parents=True, exist_ok=True)
    for name in ("beneficiary", "provider", "claim"):
        getattr(extract, name).to_csv(args.output / f"{name}.csv", sep="|", index=False, lineterminator="\n")
    print(f"{BANNER}. {len(extract.claim)} claim lines written to {args.output}")


if __name__ == "__main__":
    main()
