"""Load the analysis frame into a local SQLite star schema.

    python -m plc.mart                 # build/plc.db from the source file
    python -m plc.mart --run-queries   # also print the example query results
"""
from __future__ import annotations

import argparse
import re
import sqlite3
from pathlib import Path

import pandas as pd

from plc import config, transform

SQL_DIR = config.ROOT / "sql"


def build_database(df: pd.DataFrame, connection: sqlite3.Connection) -> None:
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))

    cohorts = {name: key for key, name in enumerate(config.COHORTS, start=1)}
    connection.executemany(
        "INSERT INTO dim_cohort VALUES (?, ?, ?, ?)",
        [(cohorts[c], c, str(start), str(end)) for c, (start, end) in config.COHORT_WINDOWS.items()],
    )

    def dimension(table: str, values: pd.Series, extra=None) -> dict:
        keys = {value: key for key, value in enumerate(sorted(values.dropna().unique()), start=1)}
        for value, key in keys.items():
            row = (key, str(value)) + ((extra(value),) if extra else ())
            connection.execute(f"INSERT INTO {table} VALUES ({', '.join('?' * len(row))})", row)
        return keys

    cancers = dimension("dim_cancer_type", df["Cancer_Type_Simple"])
    routes = dimension("dim_presentation", df["Mode_Presentation"])
    treatments = dimension("dim_treatment", df["Treatment_grps"], extra=transform.treatment_category)

    facts = [
        (
            number, cohorts[r.Cohort], cancers[r.Cancer_Type_Simple], routes[r.Mode_Presentation],
            treatments.get(r.Treatment_grps) if pd.notna(r.Treatment_grps) else None,
            int(r.Month), str(r.Age_Group),
            None if pd.isna(r.Size) else float(r.Size),
            float(r.Survival_Months), int(r.Death_Flag),
        )
        for number, r in enumerate(df.itertuples(), start=1)
    ]
    connection.executemany(f"INSERT INTO fact_referral VALUES ({', '.join('?' * 10)})", facts)
    connection.commit()


def named_queries() -> dict[str, str]:
    text = (SQL_DIR / "queries.sql").read_text(encoding="utf-8")
    parts = re.split(r"^-- name: (\w+)\s*$", text, flags=re.MULTILINE)
    return {name: sql.strip() for name, sql in zip(parts[1::2], parts[2::2], strict=True)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the local SQLite mart.")
    parser.add_argument("--input", type=Path, default=config.RAW_PATH)
    parser.add_argument("--output", type=Path, default=config.ROOT / "build" / "plc.db")
    parser.add_argument("--run-queries", action="store_true")
    args = parser.parse_args()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.unlink(missing_ok=True)
    with sqlite3.connect(args.output) as connection:
        build_database(transform.load_analysis_frame(args.input), connection)
        if args.run_queries:
            for name, sql in named_queries().items():
                print(f"\n== {name}")
                print(pd.read_sql_query(sql, connection).round(1).to_string(index=False))
    connection.close()
    print(f"\nDatabase written to {args.output}")


if __name__ == "__main__":
    main()
