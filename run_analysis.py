#!/usr/bin/env python3
"""Regenerate every aggregate report from the source file.

    python run_analysis.py          # write the reports
    python run_analysis.py --check  # fail if the committed reports are out of date
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from plc import config, metrics, privacy, publication, quality, report, transform

COHORT_DIM = pd.DataFrame(
    [{"cohort": c, "window_start": start, "window_end": end} for c, (start, end) in config.COHORT_WINDOWS.items()]
    + [{"cohort": metrics.CHANGE, "window_start": None, "window_end": None}]
)


def metric_dim() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "metric_id": m.metric_id, "name": m.name, "definition": m.definition, "unit": m.unit,
                "change_row_holds": m.change_type, "method": m.method, "primary": m.primary,
            }
            for m in metrics.CATALOGUE
        ]
    )


def build(input_path: Path, out: Path, compare_published: bool) -> None:
    raw = transform.read_csv_with_fallback(input_path)
    checks = quality.run_checks(raw)
    quality.raise_on_errors(checks)
    clean = transform.prepare_dataframe(raw)
    reconciliation = quality.reconcile(raw, clean)
    quality.raise_on_errors(reconciliation)

    table = metrics.compute(clean)
    safe = privacy.suppress_metrics(table)

    (out / "reports" / "bi").mkdir(parents=True, exist_ok=True)
    (out / "docs").mkdir(parents=True, exist_ok=True)

    def write_csv(frame: pd.DataFrame, name: str) -> None:
        frame.round(4).to_csv(out / name, index=False, lineterminator="\n")

    write_csv(safe, "reports/bi/fact_metric.csv")
    write_csv(metric_dim(), "reports/bi/dim_metric.csv")
    write_csv(COHORT_DIM, "reports/bi/dim_cohort.csv")
    if compare_published:
        write_csv(publication.reconcile_published(clean, table), "reports/publication_reconciliation.csv")
    (out / "reports" / "data_quality.md").write_text(
        report.data_quality(checks + reconciliation, quality.missingness(clean)), encoding="utf-8"
    )
    (out / "analysis_summary.md").write_text(report.executive_summary(safe, len(clean)), encoding="utf-8")
    (out / "docs" / "lineage.md").write_text(report.lineage(), encoding="utf-8")


def differences(fresh: Path, committed: Path) -> list[str]:
    """Compare regenerated files with committed ones, allowing tiny floating-point noise."""
    stale = []
    for new in sorted(p for p in fresh.rglob("*") if p.is_file()):
        name = new.relative_to(fresh)
        old = committed / name
        if not old.exists():
            stale.append(f"{name}: missing")
        elif new.suffix == ".csv":
            a, b = pd.read_csv(new), pd.read_csv(old)
            numeric = a.select_dtypes("number").columns
            same = (
                a.shape == b.shape
                and list(a.columns) == list(b.columns)
                and a.drop(columns=numeric).fillna("").astype(str).equals(b.drop(columns=numeric).fillna("").astype(str))
                and np.allclose(a[numeric].to_numpy(float), b[numeric].to_numpy(float), rtol=1e-3, atol=1e-3, equal_nan=True)
            )
            if not same:
                stale.append(f"{name}: values differ")
        elif new.read_text(encoding="utf-8") != old.read_text(encoding="utf-8"):
            stale.append(f"{name}: text differs")
    return stale


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, default=config.RAW_PATH)
    parser.add_argument("--outdir", type=Path, default=config.ROOT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    is_study_data = args.input.resolve() == config.RAW_PATH.resolve()
    if not is_study_data and args.outdir.resolve() == config.ROOT.resolve():
        parser.error("use --outdir with --input so other data cannot overwrite the study reports")

    if not args.check:
        build(args.input, args.outdir, compare_published=is_study_data)
        print(f"Reports written under {args.outdir}")
        return 0

    with tempfile.TemporaryDirectory() as tmp:
        build(args.input, Path(tmp), compare_published=is_study_data)
        stale = differences(Path(tmp), args.outdir)
    for line in stale:
        print(f"STALE {line}")
    print("Reports are up to date." if not stale else "Run `python run_analysis.py` and commit the result.")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
