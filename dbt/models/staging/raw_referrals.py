"""Decode the source file and number its rows. All cleaning happens in SQL.

The published file is Windows-1252, which DuckDB cannot read without downloading an extension.
"""
import pandas as pd


def model(dbt, session):
    dbt.config(materialized="table")
    source_file = dbt.config.meta_get("source_file")
    for encoding in ("utf-8", "cp1252", "latin1"):
        try:
            frame = pd.read_csv(source_file, dtype=str, keep_default_na=False, encoding=encoding)
            break
        except UnicodeDecodeError:
            continue
    frame.insert(0, "record_number", range(1, len(frame) + 1))
    return frame
