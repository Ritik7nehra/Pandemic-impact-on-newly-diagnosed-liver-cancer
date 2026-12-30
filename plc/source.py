"""Check the repository CSV against the spreadsheet the study authors published.

Download the file yourself from https://doi.org/10.25405/data.ncl.19590727.v2 and pass its path:

    python -m plc.source "Newcastle DATASET PLC 2019-2021.xlsx"

The published file stores categories as numbers and has no codebook, so
reference/codebook.csv records the label this project uses for each number.
Only column names and counts are printed, never record values.
"""
from __future__ import annotations

import argparse
import hashlib
import math
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from plc import config
from plc.transform import ENCODINGS

CODEBOOK_PATH = config.ROOT / "reference" / "codebook.csv"
PUBLISHED_MD5 = "5733634715a5cb386a45c65d34323eae"  # version 2 of the deposit
PUBLISHED_BLANKS = {"", "-99", "#NULL!"}
LOCAL_BLANKS = {"", "NA"}


@dataclass(frozen=True)
class Comparison:
    published_rows: int
    local_rows: int
    published_only: list[str]
    local_only: list[str]
    mismatches: dict[str, int]

    @property
    def ok(self) -> bool:
        return self.published_rows == self.local_rows and not self.local_only and not self.mismatches


def read_codebook(path: Path = CODEBOOK_PATH) -> dict[str, dict[str, str]]:
    book: dict[str, dict[str, str]] = {}
    for row in pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8").itertuples():
        book.setdefault(row.column, {})[row.code] = row.label
    return book


def _text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def read_published(path: Path) -> tuple[list[str], list[dict[str, str | None]]]:
    """First sheet of the workbook, without the empty padding rows."""
    import openpyxl  # only this check needs it

    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        rows = book.worksheets[0].iter_rows(values_only=True)
        header = [_text(name) for name in next(rows)]
        records = []
        for row in rows:
            record = {name: None if _text(value) in PUBLISHED_BLANKS else _text(value) for name, value in zip(header, row, strict=False)}
            if any(value is not None for value in record.values()):
                records.append(record)
    finally:
        book.close()
    return header, records


def read_local(path: Path = config.RAW_PATH) -> tuple[list[str], list[dict[str, str | None]]]:
    for encoding in ENCODINGS:
        try:
            frame = pd.read_csv(path, dtype=str, keep_default_na=False, encoding=encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise RuntimeError(f"Could not read {path}")
    records = [{name: None if value.strip() in LOCAL_BLANKS else value.strip() for name, value in row.items()} for row in frame.to_dict("records")]
    return list(frame.columns), records


def _same(published: str | None, local: str | None, labels: dict[str, str] | None) -> bool:
    if published is None or local is None:
        return published is None and local is None
    if labels is not None:
        return labels.get(published) == local
    try:
        return math.isclose(float(published), float(local), rel_tol=0, abs_tol=1e-9)
    except ValueError:
        return published == local


def compare(published: tuple, local: tuple, codebook: dict[str, dict[str, str]]) -> Comparison:
    """Compare cell by cell, matching rows by their order."""
    published_header, published_rows = published
    local_header, local_rows = local
    mismatches: dict[str, int] = {}
    if len(published_rows) == len(local_rows):
        for name in (n for n in local_header if n in published_header):
            differing = sum(not _same(p[name], q[name], codebook.get(name)) for p, q in zip(published_rows, local_rows, strict=True))
            if differing:
                mismatches[name] = differing
    return Comparison(
        len(published_rows),
        len(local_rows),
        [n for n in published_header if n not in local_header],
        [n for n in local_header if n not in published_header],
        mismatches,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare the repository CSV with the authors' published spreadsheet.")
    parser.add_argument("published", type=Path, help="the downloaded .xlsx file")
    parser.add_argument("--csv", type=Path, default=config.RAW_PATH)
    parser.add_argument("--codebook", type=Path, default=CODEBOOK_PATH)
    args = parser.parse_args(argv)

    same_file = hashlib.md5(args.published.read_bytes(), usedforsecurity=False).hexdigest() == PUBLISHED_MD5
    print("Spreadsheet checksum:", "matches version 2 of the deposit" if same_file else "differs from version 2 of the deposit")
    result = compare(read_published(args.published), read_local(args.csv), read_codebook(args.codebook))
    print(f"Records: {result.published_rows} published, {result.local_rows} in {args.csv.name}")
    if result.published_only:
        print("Columns only in the spreadsheet:", ", ".join(result.published_only))
    if result.local_only:
        print("Columns only in the CSV:", ", ".join(result.local_only))
    for name, count in result.mismatches.items():
        print(f"Differing cells in {name}: {count}")
    print("Result:", "every shared cell matches" if result.ok else "the files do not match")
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
