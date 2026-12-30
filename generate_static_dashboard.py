#!/usr/bin/env python3
"""Write a self-contained HTML summary built only from suppressed aggregates."""
from __future__ import annotations

import argparse
import html
from pathlib import Path

import pandas as pd
import plotly.io as pio

from plc import charts, config, metrics, privacy, report, transform

STYLE = """
body{margin:0;background:#08111f;color:#f8fafc;font-family:system-ui,-apple-system,"Segoe UI",sans-serif;line-height:1.55}
main{width:min(1180px,94vw);margin:0 auto;padding:32px 0 56px}
h1{font-size:clamp(28px,4vw,44px);line-height:1.1;margin:0 0 12px}
p,li{color:#cbd3e1}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:18px;margin-top:24px}
.chart{background:#101c2f;border:1px solid rgba(255,255,255,.1);border-radius:16px;padding:10px;min-width:0}
@media(max-width:520px){.grid{grid-template-columns:1fr}}
"""


def figures(df: pd.DataFrame, table: pd.DataFrame) -> list:
    hcc = df[df["Cancer_Type_Simple"] == "HCC"]
    return [
        charts.monthly_referrals(df),
        charts.referrals_by_type(df),
        charts.cohort_share(df, "Mode_Presentation", "How did patients come to attention?", ("Surveillance", "Incidental", "Symptomatic")),
        charts.cohort_share(hcc, "Tumour_Size_Group", "Were HCC tumours larger at presentation?", ("<20 mm", "20-49 mm", "50-99 mm", "100+ mm", "Unknown")),
        charts.cohort_share(df[df["Treatment_grps"].notna()], "Treatment_Category", "Did first-line treatment change?", config.TREATMENT_CATEGORIES),
        charts.median_wait(table),
        charts.survival_curves(df, "HCC"),
        charts.survival_curves(df, "ICC"),
    ]


def inline_markdown(text: str) -> str:
    """Bold markers only; everything else is escaped."""
    parts = html.escape(text).split("**")
    return "".join(f"<strong>{part}</strong>" if i % 2 else part for i, part in enumerate(parts))


def build(df: pd.DataFrame, plotly_source: str | bool = True) -> str:
    table = privacy.suppress_metrics(metrics.compute(df))
    blocks = "".join(
        "<div class='chart'>"
        + pio.to_html(fig, include_plotlyjs=plotly_source if index == 0 else False, full_html=False,
                      div_id=f"chart-{index}", config={"displayModeBar": False, "responsive": True})
        + "</div>"
        for index, fig in enumerate(figures(df, table))
    )
    findings = "".join(f"<li>{inline_markdown(line)}</li>" for line in report.findings(table))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Liver cancer referrals before and during the pandemic</title><style>{STYLE}</style></head>
<body><main>
<h1>Liver cancer referrals before and during the pandemic</h1>
<p>{len(df)} newly diagnosed referrals to the Newcastle-upon-Tyne HPB multidisciplinary team, March 2019-February 2020
against March 2020-February 2021. Survival censored at {config.CENSUS_DATE:%d %B %Y}.</p>
<h2>Findings</h2><ul>{findings}</ul>
<p><strong>Limits:</strong> one centre, one baseline year, referred patients only, unadjusted comparisons,
and retrospective (pre-pandemic) against prospective (pandemic) data collection. Nothing here shows
that the pandemic caused a change. Not for clinical decisions. Counts of 1-{config.SMALL_CELL - 1} are not shown.
Bracketed IDs are defined in the repository's <code>docs/lineage.md</code>.</p>
<section class="grid">{blocks}</section>
<p>Data: Geh D, Reeves H. Newcastle University, <a style="color:#7fb8ff" href="https://doi.org/10.25405/data.ncl.19590727.v2">doi:10.25405/data.ncl.19590727.v2</a>,
CC BY 4.0. Aggregated and re-analysed for this project.</p>
</main></body></html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=config.RAW_PATH)
    parser.add_argument("--output", type=Path, default=config.ROOT / "static_dashboard.html")
    parser.add_argument("--cdn", action="store_true", help="load Plotly from its CDN instead of embedding it (much smaller file)")
    args = parser.parse_args()
    if args.input.resolve() != config.RAW_PATH.resolve() and args.output.resolve() == (config.ROOT / "static_dashboard.html").resolve():
        parser.error("use --output with --input so other data cannot overwrite the study page")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(build(transform.load_analysis_frame(args.input), "cdn" if args.cdn else True), encoding="utf-8")
    print(f"Static dashboard written to {args.output}")


if __name__ == "__main__":
    main()
