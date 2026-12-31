#!/usr/bin/env python3
"""Write a self-contained interactive page built only from suppressed aggregates."""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

import pandas as pd

from plc import config, page, transform

WEB = config.ROOT / "plc" / "web"


def assemble(data: dict) -> str:
    """One HTML file with the styles, script and data inside, so it needs no network."""
    read = lambda name: (WEB / name).read_text(encoding="utf-8").rstrip("\n")  # noqa: E731
    findings = "".join(
        f"<li><strong>{html.escape(f['title'])} ({html.escape(f['population'])}):</strong> {html.escape(f['text'])}</li>"
        for f in data["findings"]
    )
    # "<" is escaped so that no text in the data can end the script element early.
    encoded = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    out = read("page.html").replace("/*STYLE*/", read("page.css")).replace("/*SCRIPT*/", read("page.js"))
    return out.replace("<!--FINDINGS-->", findings).replace("/*DATA*/", encoded) + "\n"


def build(df: pd.DataFrame) -> str:
    return assemble(page.payload(df))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=config.RAW_PATH)
    parser.add_argument("--output", type=Path, default=config.ROOT / "static_dashboard.html")
    args = parser.parse_args()
    if args.input.resolve() != config.RAW_PATH.resolve() and args.output.resolve() == (config.ROOT / "static_dashboard.html").resolve():
        parser.error("use --output with --input so other data cannot overwrite the study page")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(build(transform.load_analysis_frame(args.input)), encoding="utf-8")
    print(f"Static dashboard written to {args.output}")


if __name__ == "__main__":
    main()
