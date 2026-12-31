"""Streamlit dashboard. Shows aggregates only unless row-level access is switched on locally.

    streamlit run app.py
    PLC_DATA_PATH=build/synthetic.csv streamlit run app.py   # demonstrate with fabricated records
    PLC_ALLOW_ROW_LEVEL=1 streamlit run app.py               # trusted local use only
"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import streamlit as st

from plc import charts, config, metrics, privacy, quality, report, spc, transform

DATA_OVERRIDE = os.environ.get("PLC_DATA_PATH")
ALLOW_ROW_LEVEL = os.environ.get("PLC_ALLOW_ROW_LEVEL") == "1"
NOT_RECORDED = "Not recorded"
FILTERS = (
    ("Cohort", "Cohort", config.COHORTS),
    ("Cancer type", "Cancer_Type_Simple", config.CANCER_TYPES),
    ("Gender", "Gender", ()),
    ("Age band", "Age_Group", ("<50", "50-59", "60-69", "70-79", "80+")),
    ("Mode of presentation", "Mode_Presentation", ("Surveillance", "Incidental", "Symptomatic")),
    ("Treatment category", "Treatment_Category", config.TREATMENT_CATEGORIES),
    ("Etiology", "Etiology", ()),
    ("Cirrhosis status", "Has_Cirrhosis", ("Cirrhosis", "No cirrhosis", NOT_RECORDED)),
)

st.set_page_config(page_title="Liver cancer service impact", page_icon="LC", layout="wide")
st.markdown(
    "<style>.block-container{padding-top:2rem;} [data-testid='stMetricValue']{font-size:1.7rem;}</style>",
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def load_data(override: str | None) -> pd.DataFrame:
    if override:
        return transform.load_analysis_frame(Path(override))
    if not config.CLEAN_PATH.exists():
        st.error(f"Clean data file not found: {config.CLEAN_PATH.name}. Run `python prepare_data.py` first.")
        st.stop()
    return pd.read_csv(config.CLEAN_PATH)


@st.cache_data(show_spinner=False)
def safe_metrics(df: pd.DataFrame) -> pd.DataFrame:
    return privacy.suppress_metrics(metrics.compute(df))


@st.cache_data(show_spinner=False)
def quality_report(override: str | None) -> tuple[pd.DataFrame, pd.DataFrame]:
    raw = transform.read_csv_with_fallback(Path(override) if override else config.RAW_PATH)
    clean = transform.prepare_dataframe(raw)
    checks = quality.run_checks(raw) + quality.reconcile(raw, clean)
    rows = [{"ID": c.check_id, "Check": c.name, "Severity": c.severity, "Affected": c.affected, "Result": "pass" if c.passed else "flagged"} for c in checks]
    return pd.DataFrame(rows), quality.missingness(clean)


def filter_data(df: pd.DataFrame) -> pd.DataFrame:
    """Every filter defaults to all values, with missing shown as its own choice so nothing drops silently."""
    st.sidebar.header("Filters")
    keep = pd.Series(True, index=df.index)
    for label, column, preferred in FILTERS:
        values = df[column].astype("string").fillna(NOT_RECORDED)
        present = set(values)
        options = [v for v in preferred if v in present] + sorted(present - set(preferred))
        chosen = st.sidebar.multiselect(label, options, default=options, key=column)
        keep &= values.isin(chosen)
    selected = df[keep]
    st.sidebar.caption(f"Showing **{len(selected)}** of **{len(df)}** records.")
    st.sidebar.caption(f"Counts of 1-{config.SMALL_CELL - 1} are hidden. Selections under {config.MIN_GROUP} records show nothing.")
    return selected


def plot(fig) -> None:
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def metric_table(table: pd.DataFrame, ids: tuple[str, ...]) -> None:
    """The numbers behind a tab's charts, with definitions."""
    rows = []
    for mid in ids:
        meta = metrics.BY_ID[mid]
        for pop in meta.populations:
            change = metrics.get(table, mid, pop, metrics.CHANGE)
            cells = {}
            for cohort in config.COHORTS:
                if meta.change_type in ("association", "test only", "hazard ratio"):
                    cells[cohort] = ""  # these compare the cohorts directly
                    continue
                row = metrics.get(table, mid, pop, cohort)
                if row["suppressed"]:
                    cells[cohort] = "hidden"
                else:
                    cells[cohort] = "" if pd.isna(row["value"]) else report.fmt(row["value"], meta.unit)

            summary = ""
            if change["suppressed"]:
                summary = "hidden"
            elif not pd.isna(change["value"]) and meta.change_type != "test only":
                summary = f"{change['value']:.2f}"
                if not pd.isna(change["ci_low"]):
                    summary += f" ({change['ci_low']:.2f} to {change['ci_high']:.2f})"
            rows.append(
                {
                    "ID": mid, "Metric": meta.name, "Population": pop, **cells,
                    "Comparison": summary, "Comparison is": meta.change_type,
                    "p": report.p_text(change["p_value"]).replace("p ", ""),
                }
            )
    with st.expander("Numbers and definitions behind these charts"):
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        for mid in ids:
            meta = metrics.BY_ID[mid]
            st.caption(f"**{mid} {meta.name}.** {meta.definition} Method: {meta.method}.")


def render_overview(df: pd.DataFrame, full: pd.DataFrame) -> None:
    table = safe_metrics(full)
    st.subheader("What changed, for all records")
    st.caption("This summary ignores the sidebar filters, so it always describes the full study cohort.")
    cards = st.columns(4)
    for column, mid, pop, label in zip(
        cards, ("M01", "M02", "M07", "M17"), ("All PLC", "HCC", "HCC", "ICC"),
        ("Referrals", "HCC symptomatic", "HCC mean tumour size", "ICC alive at 9 months"), strict=True,
    ):
        unit = metrics.BY_ID[mid].unit
        before, after = (metrics.get(table, mid, pop, c)["value"] for c in config.COHORTS)
        if pd.isna(before) or pd.isna(after):
            column.metric(f"{label} [{mid}]", "not shown")
            continue
        delta = after - before
        suffix = {"%": " points", "count": "", "mm": " mm"}[unit]
        column.metric(f"{label} [{mid}]", report.fmt(after, unit), f"{delta:+.0f}{suffix} from {report.fmt(before, unit)}", delta_color="off")
    everything = len(df) == len(full)
    plot(charts.referrals_over_time(df, monthly=everything))
    if everything:
        st.caption("Referrals by month of first MDT discussion. [M01]")
    else:
        st.caption("Filtered referrals by quarter of first MDT discussion: single months are too small to show once records are left out. [M01]")
    for line in report.findings(table):
        st.markdown(f"- {line}")
    summary = report.executive_summary(table, len(full))
    with st.expander("Uncertainty, caveats and suggested actions", expanded=False):
        st.markdown(summary[summary.index("## How much to trust this"):])
    st.download_button("Download executive summary (Markdown)", summary, "executive_summary.md", "text/markdown")


def render_pandemic_impact(df: pd.DataFrame, table: pd.DataFrame) -> None:
    left, right = st.columns(2)
    with left:
        plot(charts.referrals_by_type(df))
        st.caption("New HCC and ICC referrals in each 12-month window. [M01]")
    with right:
        plot(charts.cohort_share(df, "Mode_Presentation", "How did patients come to attention?", ("Surveillance", "Incidental", "Symptomatic")))
        st.caption("Share of each cohort by route. [M02, M03, M04, M05]")
    left, right = st.columns(2)
    with left:
        plot(charts.cohort_share(df, "Tumour_Size_Group", "Were tumours larger at presentation?", ("<20 mm", "20-49 mm", "50-99 mm", "100+ mm", "Unknown")))
        st.caption("Largest recorded diameter, banded. [M06, M07]")
    with right:
        hcc = df[df["Cancer_Type_Simple"] == "HCC"]
        hcc = hcc.assign(HCC_BCLC_Stage=hcc["HCC_BCLC_Stage"].astype("string").replace({"0": "0-A", "A": "0-A"}))
        plot(charts.cohort_share(hcc, "HCC_BCLC_Stage", "Was HCC more advanced? (BCLC stage)", ("0-A", "B", "C", "D")))
        st.caption("Share of HCC referrals in each cohort, with very early and early stage combined. [M08, M10]")
    left, right = st.columns(2)
    with left:
        plot(charts.cohort_share(df[df["Cancer_Type_Simple"] == "ICC"], "ICC_TNM_Stage", "Was ICC more advanced? (TNM stage)", ("I", "II", "III", "IV")))
        st.caption("Share of ICC referrals in each cohort. [M08, M09]")
    metric_table(table, ("M01", "M02", "M03", "M04", "M05", "M06", "M07", "M08", "M09", "M10", "M11"))


def render_clinical_profile(df: pd.DataFrame, table: pd.DataFrame) -> None:
    st.caption("Is the case mix comparable? Differences here can explain differences elsewhere.")
    charts_to_draw = (
        ("Age_Group", "Did the age mix change?", ("<50", "50-59", "60-69", "70-79", "80+"), "M23"),
        ("Gender", "Did the gender mix change?", (), "M25"),
        ("Etiology", "Did the underlying liver disease change? (HCC)", (), "HCC only; not recorded for ICC"),
        ("Has_Cirrhosis", "Did the share with cirrhosis change? (HCC)", ("Cirrhosis", "No cirrhosis", NOT_RECORDED), "M26, HCC only"),
        ("PS", "Were patients less fit?", ("0", "1", "2", "3", "4"), "M24"),
    )
    columns = st.columns(2)
    for index, (column, title, order, ref) in enumerate(charts_to_draw):
        frame = df.assign(PS=df["PS"].astype("Int64").astype("string")) if column == "PS" else df
        if column in ("Etiology", "Has_Cirrhosis"):
            frame = frame[frame["Cancer_Type_Simple"] == "HCC"]
        with columns[index % 2]:
            plot(charts.cohort_share(frame, column, title, order))
            st.caption(f"[{ref}]")
    metric_table(table, ("M23", "M24", "M25", "M26"))


def render_treatment_survival(df: pd.DataFrame, table: pd.DataFrame) -> None:
    left, right = st.columns([1.2, 1])
    with left:
        recorded = df[df["Treatment_grps"].notna()]
        plot(charts.cohort_share(recorded, "Treatment_Category", "Did first-line treatment change?", config.TREATMENT_CATEGORIES))
        st.caption("Share of records with a treatment recorded. Curative intent = transplant, resection or ablation. [M12, M13]")
    with right:
        plot(charts.median_wait(table))
        st.caption("Active treatment only, negative times excluded. [M14]")
    left, right = st.columns(2)
    for column, population in zip((left, right), config.CANCER_TYPES, strict=True):
        with column:
            plot(charts.survival_curves(df, population))
    st.caption(
        f"Kaplan-Meier estimate, censored at {config.CENSUS_DATE:%d %B %Y}. The dotted line marks 9 months, which every living patient "
        "reached; to its right the pandemic cohort has less follow-up. Curves stop when fewer than 10 remain at risk. [M16-M22]"
    )
    metric_table(table, ("M12", "M13", "M14", "M16", "M17", "M18", "M19", "M20", "M21", "M22"))


def render_surveillance(df: pd.DataFrame, table: pd.DataFrame) -> None:
    hcc = df[df["Cancer_Type_Simple"] == "HCC"]
    st.caption("Surveillance applies to people with known liver disease; these fields are recorded for HCC only.")
    left, right = st.columns(2)
    with left:
        labelled = hcc.assign(Surveillance_programme=hcc["Surveillance_programme"].map({"Y": "In programme", "N": "Not in programme"}))
        plot(charts.cohort_share(labelled, "Surveillance_programme", "In a surveillance programme?"))
    with right:
        monitored = hcc[(hcc["Surveillance_programme"] == "Y") & hcc["Surveillance_effectiveness"].notna()]
        plot(charts.cohort_share(monitored, "Surveillance_effectiveness", "Did adherence hold up?", ("Consistent", "Inconsistent", "Missed")))
        st.caption("Programme patients with adherence recorded. [M15]")
    left, right = st.columns(2)
    with left:
        plot(charts.cohort_share(hcc[hcc["Mode_Presentation"] == "Surveillance"], "Mode_of_surveillance_detection", "Which test found the cancer?"))
    with right:
        plot(charts.cohort_share(hcc[hcc["Mode_Presentation"] == "Incidental"], "Type_of_incidental_finding", "Where were incidental cancers found?"))
    metric_table(table, ("M15",))


def render_improvement(full: pd.DataFrame) -> None:
    st.caption("This tab uses all referrals and ignores the sidebar filters: splitting by month and subgroup gives counts too small to show.")
    counts = spc.monthly_counts(full)
    if not spc.can_show(counts):
        st.info(f"Not shown: at least one month has 1-{config.SMALL_CELL - 1} referrals.")
        return
    plot(charts.control_chart(counts))
    st.caption(
        "c-chart with limits from the 12 pre-pandemic months, held fixed. 12 points give provisional limits, and season cannot be "
        "separated from the change. A signal is not a cause. [M01]"
    )
    found = spc.signals(counts, spc.c_chart(counts.iloc[: spc.BASELINE]))
    st.markdown("**Signals**\n\n" + ("\n".join(f"- {spc.describe(s, counts)}" for s in found) or "- None."))
    st.caption("The rules, a surveillance driver diagram and a fictional improvement cycle are in `docs/quality_improvement.md`.")


def render_quality(df: pd.DataFrame, table: pd.DataFrame) -> None:
    checks, missing = quality_report(DATA_OVERRIDE)
    st.subheader("Can the data be trusted?")
    st.dataframe(checks, width="stretch", hide_index=True)
    plot(charts.missingness(missing))
    st.subheader("Export")
    st.download_button(
        "Download aggregate metrics for this selection (CSV)",
        table.round(4).to_csv(index=False).encode("utf-8"), "aggregate_metrics.csv", "text/csv",
    )
    st.caption("Aggregates only, with small cells removed.")
    if ALLOW_ROW_LEVEL:
        st.warning("Row-level access is on. Do not use this on a shared or public deployment.")
        st.dataframe(df, width="stretch", hide_index=True)


def main() -> None:
    full = load_data(DATA_OVERRIDE)
    selected = filter_data(full)
    st.title("Liver cancer referrals before and during the pandemic")
    st.caption(
        "Newly diagnosed primary liver cancer referred to the Newcastle-upon-Tyne HPB multidisciplinary team, "
        "March 2019-February 2020 against March 2020-February 2021. Descriptive; not for clinical decisions. "
        "Data: Geh & Reeves, Newcastle University, CC BY 4.0, doi:10.25405/data.ncl.19590727."
    )
    if DATA_OVERRIDE:
        st.info(f"Alternate input in use ({Path(DATA_OVERRIDE).name}). These are not the study results.")
    if len(selected) < config.MIN_GROUP:
        st.warning(f"Fewer than {config.MIN_GROUP} records match. Widen the filters to see results.")
        return
    table = safe_metrics(selected)
    tabs = st.tabs(["Overview", "Pandemic impact", "Clinical profile", "Treatment and survival", "Surveillance", "Quality improvement", "Data quality and export"])
    with tabs[0]:
        render_overview(selected, full)
    with tabs[1]:
        render_pandemic_impact(selected, table)
    with tabs[2]:
        render_clinical_profile(selected, table)
    with tabs[3]:
        render_treatment_survival(selected, table)
    with tabs[4]:
        render_surveillance(selected, table)
    with tabs[5]:
        render_improvement(full)
    with tabs[6]:
        render_quality(selected, table)


main()
