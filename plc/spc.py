"""Control chart of monthly referrals, and the rules that flag special-cause variation.

    python -m plc.spc          # rewrite the results block in docs/quality_improvement.md
    python -m plc.spc --check  # fail if that block is out of date

Limits come from the 12 pre-pandemic months only and are then held fixed, so later months are
judged against how referrals behaved before. A signal says that months differ from that baseline.
It does not say why.

The thresholds of the five rules are those in Provost and Murray, The Health Care Data Guide, figure 4.5.
Two choices are this module's own: the two-of-three rule needs both points on the same side (stricter
than the figure), and points on the centre line (runs) and repeated values (trends) are not counted.
"""
from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd

from plc import config

DOC = config.ROOT / "docs" / "quality_improvement.md"
START, END = "<!-- spc:start -->", "<!-- spc:end -->"
BASELINE = 12  # months
STAR = " \\*"  # an escaped asterisk in Markdown
SHIFT, TREND, HUGGING = 8, 6, 15

RULES = {
    "outside": "a point outside the limits",
    "shift": f"{SHIFT} or more points in a row on one side of the centre line",
    "trend": f"{TREND} or more points in a row all rising or all falling",
    "two_of_three": "two of three points in a row more than two sigma from the centre, on the same side",
    "hugging": f"{HUGGING} or more points in a row within one sigma of the centre",
}


@dataclass(frozen=True)
class Limits:
    centre: float
    sigma: float
    lower: float
    upper: float


@dataclass(frozen=True)
class Signal:
    rule: str
    points: tuple[int, ...]  # positions in the series
    direction: str  # "above", "below", "rising", "falling" or "near the centre"


def c_chart(baseline) -> Limits:
    """For counts per equal period: sigma is the square root of the mean (Poisson)."""
    centre = float(np.mean(baseline))
    sigma = math.sqrt(centre)
    return Limits(centre, sigma, max(0.0, centre - 3 * sigma), centre + 3 * sigma)


def individuals_chart(baseline) -> Limits:
    """XmR chart: sigma from the average moving range. Used here as a check on the c-chart."""
    values = np.asarray(baseline, dtype=float)
    centre = float(values.mean())
    sigma = float(np.abs(np.diff(values)).mean() / 1.128)
    return Limits(centre, sigma, max(0.0, centre - 3 * sigma), centre + 3 * sigma)


def _side(difference: float) -> int:
    return int(difference > 0) - int(difference < 0)


def _shifts(values, centre: float):
    run: list[int] = []
    side = 0
    for i, value in enumerate(values):
        here = _side(value - centre)
        if here == 0:  # a point on the centre line neither breaks nor extends a run
            continue
        if here != side:
            if len(run) >= SHIFT:
                yield Signal("shift", tuple(run), "above" if side > 0 else "below")
            run, side = [], here
        run.append(i)
    if len(run) >= SHIFT:
        yield Signal("shift", tuple(run), "above" if side > 0 else "below")


def _trends(values):
    distinct = [i for i in range(len(values)) if i == 0 or values[i] != values[i - 1]]  # repeats count once
    run, direction = distinct[:1], 0
    for previous, i in zip(distinct, distinct[1:], strict=False):
        here = _side(values[i] - values[previous])
        if here != direction:
            if len(run) >= TREND:
                yield Signal("trend", tuple(run), "rising" if direction > 0 else "falling")
            run, direction = [previous], here
        run.append(i)
    if len(run) >= TREND:
        yield Signal("trend", tuple(run), "rising" if direction > 0 else "falling")


def _two_of_three(values, limits: Limits):
    for side, name in ((1, "above"), (-1, "below")):
        far = {i for i, v in enumerate(values) if side * (v - limits.centre) > 2 * limits.sigma}
        hits: set[int] = set()
        for start in range(len(values) - 2):
            window = far.intersection(range(start, start + 3))
            if len(window) >= 2:
                hits |= window
        group: list[int] = []
        for i in sorted(hits):
            if group and i - group[-1] > 2:
                yield Signal("two_of_three", tuple(group), name)
                group = []
            group.append(i)
        if group:
            yield Signal("two_of_three", tuple(group), name)


def _hugging(values, limits: Limits):
    run: list[int] = []
    for i, value in enumerate([*values, math.inf]):  # the extra point closes the last run
        if abs(value - limits.centre) < limits.sigma:
            run.append(i)
            continue
        if len(run) >= HUGGING:
            yield Signal("hugging", tuple(run), "near the centre")
        run = []


def signals(values, limits: Limits) -> list[Signal]:
    values = [float(v) for v in values]
    outside = [
        Signal("outside", (i,), "above" if v > limits.upper else "below")
        for i, v in enumerate(values)
        if v > limits.upper or v < limits.lower
    ]
    return [*outside, *_shifts(values, limits.centre), *_trends(values), *_two_of_three(values, limits), *_hugging(values, limits)]


def month_labels() -> list[str]:
    return [day.strftime("%b %Y") for start, _ in config.COHORT_WINDOWS.values() for day in pd.date_range(start, periods=12, freq="MS")]


def monthly_counts(df: pd.DataFrame) -> pd.Series:
    """Referrals in each of the 24 months, in calendar order. Month_Order 1 is March."""
    index = pd.MultiIndex.from_product([config.COHORTS, range(1, 13)])
    counts = df.groupby(["Cohort", "Month_Order"]).size().reindex(index, fill_value=0)
    return pd.Series(counts.to_numpy(int), index=month_labels())


def can_show(counts: pd.Series) -> bool:
    """False if any month has 1-4 referrals: the centre line and limits could give a hidden month away."""
    return not counts.between(1, config.SMALL_CELL - 1).any()


def flagged(found: list[Signal]) -> set[int]:
    return {i for signal in found for i in signal.points}


def describe(signal: Signal, counts: pd.Series) -> str:
    months = list(counts.index)
    first, last = months[signal.points[0]], months[signal.points[-1]]
    listed = ", ".join(f"{months[i]} ({counts.iloc[i]})" for i in signal.points)
    if signal.rule == "outside":
        return f"{first}: {counts.iloc[signal.points[0]]} referrals, {signal.direction} the {'upper' if signal.direction == 'above' else 'lower'} limit."
    if signal.rule == "shift":
        return f"{len(signal.points)} months in a row {signal.direction} the centre line, {first} to {last}."
    if signal.rule == "trend":
        return f"{len(signal.points)} months in a row {signal.direction}, {first} to {last}."
    if signal.rule == "two_of_three":
        return f"Two of three months more than two sigma {signal.direction} the centre: {listed}."
    return f"{len(signal.points)} months in a row within one sigma of the centre, {first} to {last}."


# Results block in the document -------------------------------------------------


def markdown(df: pd.DataFrame) -> str:
    counts = monthly_counts(df)
    if not can_show(counts):
        return "Not shown: at least one month has 1-4 referrals.\n"
    limits, check = c_chart(counts.iloc[:BASELINE]), individuals_chart(counts.iloc[:BASELINE])
    found, found_check = signals(counts, limits), signals(counts, check)
    marked = flagged(found)
    lines = [
        f"**Centre line {limits.centre:.2f} referrals a month; lower limit {limits.lower:.2f}; upper limit {limits.upper:.2f}** (c-chart).",
        "",
        "| Month | Before the pandemic | During the pandemic |",
        "|---|---|---|",
    ]
    for i in range(BASELINE):
        cells = [str(counts.iloc[j]) + (STAR if j in marked else "") for j in (i, i + BASELINE)]
        lines.append(f"| {config.WINDOW_MONTHS[i]} | {cells[0]} | {cells[1]} |")
    lines += ["", "\\* part of at least one signal.", "", "Signals:", ""]
    lines += [f"- {describe(s, counts)}" for s in found] or ["- None."]
    lines += [
        "",
        f"**Check with an individuals (XmR) chart** (limits {check.lower:.2f} to {check.upper:.2f}): "
        + (f"{len([s for s in found_check if s.rule == 'outside'])} months outside the limits, against "
           f"{len([s for s in found if s.rule == 'outside'])} on the c-chart; "
           f"the longest run on one side of the centre is {_longest_shift(found_check)} months."),
    ]
    return "\n".join(lines) + "\n"


def _longest_shift(found: list[Signal]) -> str:
    runs = [len(s.points) for s in found if s.rule == "shift"]
    return str(max(runs)) if runs else f"under {SHIFT}"


def with_block(document: str, block: str) -> str:
    head, rest = document.split(START)
    _, tail = rest.split(END)
    return f"{head}{START}\n{block}{END}{tail}"


def main(argv: list[str] | None = None) -> int:
    from plc import transform

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    current = DOC.read_text(encoding="utf-8")
    fresh = with_block(current, markdown(transform.load_analysis_frame()))
    if args.check:
        print("Control chart results are up to date." if fresh == current else "Run `python -m plc.spc` and commit the result.")
        return 0 if fresh == current else 1
    DOC.write_text(fresh, encoding="utf-8")
    print(f"Wrote {DOC.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
