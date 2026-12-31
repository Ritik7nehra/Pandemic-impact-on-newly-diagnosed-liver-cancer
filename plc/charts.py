"""Aggregate-only figures shared by the Streamlit app and the static page.

One colour per cohort everywhere. The pair was checked for colour-vision
separation and contrast on the dashboard's dark panel colour.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from plc import config, privacy, spc, stats

COHORT_COLORS = {config.PRE: "#338ced", config.PAN: "#e76624"}
INK, MUTED, GRID = "#f8fafc", "#a7b0c0", "rgba(255,255,255,0.10)"
MIN_AT_RISK = 10


def _layout(fig: go.Figure, title: str, x_title: str = "", y_title: str = "", height: int = 380) -> go.Figure:
    fig.update_layout(
        template="plotly_dark",
        title=dict(text=title, x=0.01, xref="container", xanchor="left", y=0.98, yref="container", yanchor="top", font=dict(size=16, color=INK)),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color=INK),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, font=dict(color=MUTED), traceorder="normal"),
        margin=dict(l=10, r=40, t=84, b=40), height=height, bargap=0.3, bargroupgap=0.08,
    )
    fig.update_xaxes(title=x_title, gridcolor=GRID, zeroline=False, tickfont=dict(color=MUTED), automargin=True)
    fig.update_yaxes(title=y_title, gridcolor=GRID, zeroline=False, tickfont=dict(color=MUTED), automargin=True)
    return fig


def cohort_share(df: pd.DataFrame, column: str, title: str, order: tuple[str, ...] = ()) -> go.Figure:
    """Share of each category within each cohort, as paired horizontal bars."""
    data = privacy.distribution(df, column) if len(df) else pd.DataFrame(columns=["Cohort", "Category", "Cases", "Percent"])
    present = list(data["Category"].unique())
    categories = [c for c in order if c in present]
    categories += sorted(c for c in present if c not in categories)
    fig = go.Figure()
    for cohort, color in COHORT_COLORS.items():
        rows = data[data["Cohort"] == cohort].set_index("Category").reindex(categories)
        if rows["Percent"].isna().all():
            continue
        cases = ["not shown" if np.isnan(n) else f"{n:.0f}" for n in rows["Cases"].astype(float)]
        fig.add_bar(
            y=categories, x=rows["Percent"], orientation="h", name=cohort, marker=dict(color=color, cornerradius=4),
            text=["" if np.isnan(v) else f"{v:.0f}%" for v in rows["Percent"]], textposition="outside", cliponaxis=False,
            customdata=cases, hovertemplate="%{y}<br>%{x:.1f}% (cases: %{customdata})<extra>" + cohort + "</extra>",
        )
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(range=[0, max(10, float(data["Percent"].max() if len(data) else 0) * 1.18)])
    return _layout(fig, title, x_title="% of cohort", height=max(300, 120 + 48 * len(categories)))


def referrals_over_time(df: pd.DataFrame, monthly: bool = True) -> go.Figure:
    """Referrals by month, or by quarter for a filtered selection.

    A month of a filtered selection can be subtracted from the same month of all records to give a
    small count for the records left out. Quarters are far less likely to do that.
    """
    labels = list(config.WINDOW_MONTHS if monthly else config.WINDOW_QUARTERS)
    periods = df["Month_Order"].astype(int) if monthly else (df["Month_Order"].astype(int) - 1) // 3 + 1
    fig = go.Figure()
    for cohort, color in COHORT_COLORS.items():
        counts = periods[df["Cohort"] == cohort].value_counts().reindex(range(1, len(labels) + 1), fill_value=0)
        if not counts.sum():
            continue
        shown = counts.where(~counts.between(1, config.SMALL_CELL - 1))
        fig.add_scatter(x=labels, y=shown.to_numpy(), name=cohort, mode="lines+markers",
                        line=dict(color=color, width=2), marker=dict(size=8), connectgaps=False)
    fig.update_yaxes(rangemode="tozero")
    fig.update_layout(hovermode="x unified")
    title, x_title = ("Did monthly referrals change?", "Month") if monthly else ("Did quarterly referrals change?", "Quarter")
    return _layout(fig, title, x_title=f"{x_title} of study window (March to February)", y_title="Referrals")


def control_chart(counts: pd.Series) -> go.Figure:
    """Monthly referrals against limits from the pre-pandemic months. Signals are diamonds, so they do not rely on colour."""
    limits = spc.c_chart(counts.iloc[: spc.BASELINE])
    marked = spc.flagged(spc.signals(counts, limits))
    months = list(counts.index)
    fig = go.Figure(go.Scatter(x=months, y=counts, mode="lines", line=dict(color=MUTED, width=1), showlegend=False, hoverinfo="skip"))
    for number, (cohort, color) in enumerate(COHORT_COLORS.items()):
        positions = range(number * 12, number * 12 + 12)
        fig.add_scatter(
            x=[months[i] for i in positions], y=[counts.iloc[i] for i in positions], mode="markers", name=cohort, legendgroup=cohort, showlegend=False,
            marker=dict(color=color, size=[13 if i in marked else 8 for i in positions], symbol=["diamond" if i in marked else "circle" for i in positions]),
            customdata=["part of a signal" if i in marked else "no signal" for i in positions],
            hovertemplate="%{x}: %{y} referrals, %{customdata}<extra></extra>",
        )
    for cohort, color in COHORT_COLORS.items():  # legend keys, so a period is never shown with the signal shape
        fig.add_scatter(x=[None], y=[None], mode="markers", name=cohort, legendgroup=cohort, marker=dict(color=color, size=9, symbol="circle"))
    fig.add_scatter(x=[None], y=[None], mode="markers", name="Diamond: part of a signal", marker=dict(color=MUTED, size=11, symbol="diamond"))
    for label, value, dash in (("Upper limit", limits.upper, "dash"), ("Centre", limits.centre, "solid"), ("Lower limit", limits.lower, "dash")):
        fig.add_hline(y=value, line=dict(color=MUTED, width=1, dash=dash))
        fig.add_annotation(x=1.0, xref="paper", xanchor="left", y=value, text=f"{label} {value:.2f}", showarrow=False, font=dict(color=MUTED, size=11))
    fig.add_vline(x=spc.BASELINE - 0.5, line=dict(color=MUTED, width=1, dash="dot"))
    fig.update_yaxes(range=[0, max(limits.upper, float(counts.max())) * 1.1])
    fig = _layout(fig, "Were monthly referrals outside the usual variation?", y_title="Referrals", height=440)
    fig.update_layout(margin=dict(r=120))
    return fig


def referrals_by_type(df: pd.DataFrame) -> go.Figure:
    counts = privacy.suppress_counts(pd.crosstab(df["Cohort"], df["Cancer_Type_Simple"]))
    fig = go.Figure()
    for cohort, color in COHORT_COLORS.items():
        if cohort not in counts.index:
            continue
        row = counts.loc[cohort]
        fig.add_bar(x=list(row.index), y=row.to_numpy(), name=cohort, marker=dict(color=color, cornerradius=4),
                    text=["" if np.isnan(v) else f"{v:.0f}" for v in row], textposition="outside", cliponaxis=False)
    return _layout(fig, "Which cancer type saw the bigger fall?", y_title="Referrals")


def median_wait(table: pd.DataFrame) -> go.Figure:
    rows = table[(table["metric_id"] == "M14") & (table["cohort"] != "Change")]
    fig = go.Figure()
    for cohort, color in COHORT_COLORS.items():
        sub = rows[rows["cohort"] == cohort]
        fig.add_bar(x=sub["population"], y=sub["value"], name=cohort, marker=dict(color=color, cornerradius=4),
                    text=["" if np.isnan(v) else f"{v:.1f}" for v in sub["value"]], textposition="outside", cliponaxis=False)
    return _layout(fig, "Did the wait to first treatment change?", y_title="Median months from MDT")


def survival_curves(df: pd.DataFrame, population: str) -> go.Figure:
    """Kaplan-Meier survival read at whole months, stopped when fewer than MIN_AT_RISK remain."""
    frame = df if population == "All PLC" else df[df["Cancer_Type_Simple"] == population]
    fig = go.Figure()
    for cohort, color in COHORT_COLORS.items():
        sub = frame[frame["Cohort"] == cohort]
        time, event = sub["Survival_Months"].to_numpy(float), sub["Death_Flag"].to_numpy(bool)
        months = [m for m in range(0, 34) if (time >= m).sum() >= MIN_AT_RISK]
        if len(months) < 2:
            continue
        survival = [100.0] + [stats.survival_at(time, event, m)["value"] * 100 for m in months[1:]]
        at_risk = [int((time >= m).sum()) for m in months]
        fig.add_scatter(x=months, y=survival, name=cohort, mode="lines", line=dict(color=color, width=2, shape="hv"),
                        customdata=at_risk, hovertemplate="%{y:.0f}% alive, %{customdata} at risk")
    fig.update_yaxes(range=[0, 101])
    fig.update_xaxes(range=[0, 33])
    fig.update_layout(hovermode="x unified")
    fig.add_vline(x=9, line=dict(color=MUTED, width=1, dash="dot"))
    return _layout(fig, f"How long did patients live: {population}?", x_title="Months from MDT discussion", y_title="% alive")


def missingness(table: pd.DataFrame) -> go.Figure:
    rows = table[table["All PLC"] > 0]
    fig = go.Figure(go.Bar(x=rows["All PLC"], y=rows["column"], orientation="h", marker=dict(color="#338ced", cornerradius=4),
                           text=[f"{v:.0f}%" for v in rows["All PLC"]], textposition="outside", cliponaxis=False))
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(range=[0, 108])
    return _layout(fig, "Which fields are incomplete?", x_title="% of records missing", height=120 + 24 * len(rows))
