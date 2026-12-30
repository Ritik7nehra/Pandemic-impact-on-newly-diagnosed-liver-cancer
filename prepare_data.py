#!/usr/bin/env python3
"""Validate the source file and write the dashboard-ready file and data dictionary."""
from __future__ import annotations

import argparse
from pathlib import Path

from plc import config, quality, schema, transform


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=config.RAW_PATH)
    parser.add_argument("--output", type=Path, default=config.CLEAN_PATH)
    parser.add_argument("--dictionary", type=Path, default=config.ROOT / "data_dictionary.csv")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    raw = transform.read_csv_with_fallback(args.input)
    checks = quality.run_checks(raw)
    quality.raise_on_errors(checks)
    clean = transform.prepare_dataframe(raw)
    reconciliation = quality.reconcile(raw, clean)
    quality.raise_on_errors(reconciliation)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    clean.to_csv(args.output, index=False, lineterminator="\n")
    schema.data_dictionary().to_csv(args.dictionary, index=False, lineterminator="\n")

    for check in checks + reconciliation:
        if not check.passed:
            print(f"WARNING {check.check_id}: {check.name} - {check.affected} affected")
    print(f"Prepared {len(clean):,} rows and {len(clean.columns):,} columns")
    print(f"Clean data: {args.output}")
    print(f"Data dictionary: {args.dictionary}")


if __name__ == "__main__":
    main()
