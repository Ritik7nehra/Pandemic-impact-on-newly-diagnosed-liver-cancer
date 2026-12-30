"""Fabricated records in the source layout, for tests and demonstrations.

The probabilities are invented. They are not estimated from the study data, and
results from synthetic records say nothing about patients.

    python -m plc.synthetic --rows 400 --output build/synthetic.csv
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from plc import config
from plc.schema import RAW_FIELDS


def generate(rows: int = 400, seed: int = config.SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    def pick(options, weights):
        return str(rng.choice(options, p=np.array(weights) / np.sum(weights)))

    records = []
    for index in range(rows):
        pandemic = index >= rows * 0.55
        hcc = rng.random() < 0.7
        month = int(rng.integers(1, 13))
        row: dict = {f.name: None for f in RAW_FIELDS}
        row.update(Cancer="Y" if hcc else "N", Year="Pandemic" if pandemic else "Prepandemic", Month=month)
        row["Mode_Presentation"] = pick(
            ["Surveillance", "Incidental", "Symptomatic"], [2, 3, 5] if pandemic else [3, 4, 3]
        )
        row["Age"] = int(np.clip(rng.normal(70, 10), 30, 95))
        row["Gender"] = pick(["M", "F"], [7, 3])
        row["Size"] = None if rng.random() < 0.1 else int(np.clip(rng.lognormal(3.8, 0.6), 8, 250))
        row["PS"] = int(rng.choice(5, p=[0.3, 0.33, 0.22, 0.12, 0.03]))
        if hcc:
            row["Bleed"] = "Y" if rng.random() < 0.05 else "N"
            row["Etiology"] = pick(["NAFLD", "ARLD", "No established CLD", "HCV", "HBV"], [4, 3, 1, 1, 1])
            row["Cirrhosis"] = "Y" if rng.random() < 0.7 else "N"
            row["HCC_TNM_Stage"] = pick(["I", "II", "IIIA+IIIB", "IV"], [4, 2, 3, 1])
            row["HCC_BCLC_Stage"] = pick(["0", "A", "B", "C", "D"], [3, 20, 10, 47, 20])
            row["Surveillance_programme"] = "Y" if rng.random() < 0.4 else "N"
            if row["Surveillance_programme"] == "Y":
                row["Surveillance_effectiveness"] = pick(["Consistent", "Inconsistent", "Missed"], [6, 2, 2])
        else:
            row["ICC_TNM_Stage"] = pick(["I", "II", "III", "IV"], [1, 2, 2, 5])
        row["Prev_known_cirrhosis"] = "Y" if row["Cirrhosis"] == "Y" else "N"
        if row["Mode_Presentation"] == "Incidental":
            row["Type_of_incidental_finding"] = pick(["Primary care-routine", "Secondary care-acute"], [1, 2])
        if row["Mode_Presentation"] == "Surveillance":
            row["Mode_of_surveillance_detection"] = pick(["US", "AFP alone", "CT/MRI"], [7, 2, 1])
            row["Months_from_last_surveillance"] = round(float(rng.gamma(4, 1.7)), 1)
        row["Treatment_grps"] = pick(
            ["OLTx", "Resection", "Ablation", "TACE", "SIRT", "Medical", "Supportive care"], [1, 7, 9, 14, 5, 11, 53]
        )
        if row["Treatment_grps"] != "Supportive care":
            row["Time_MDM_1st_treatment"] = round(float(rng.gamma(3, 0.6)), 2)

        # Exponential survival, censored at the census date.
        year = (2020 if pandemic else 2019) + (month > 10)
        start = pd.Timestamp(year=year, month=(month + 1) % 12 + 1, day=15)
        followed = (pd.Timestamp(config.CENSUS_DATE) - start).days / 30.4375
        survival = float(rng.exponential(22 if hcc else 12))
        row["Alive_Dead"] = "Dead" if survival < followed else "Alive"
        row["Survival_fromMDM"] = round(min(survival, followed), 2)
        records.append(row)
    return pd.DataFrame(records, columns=[f.name for f in RAW_FIELDS])


def main() -> None:
    parser = argparse.ArgumentParser(description="Write fabricated records in the source layout.")
    parser.add_argument("--rows", type=int, default=400)
    parser.add_argument("--seed", type=int, default=config.SEED)
    parser.add_argument("--output", type=Path, default=config.ROOT / "build" / "synthetic.csv")
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    generate(args.rows, args.seed).to_csv(args.output, index=False, lineterminator="\n")
    print(f"Synthetic records written to {args.output}")


if __name__ == "__main__":
    main()
