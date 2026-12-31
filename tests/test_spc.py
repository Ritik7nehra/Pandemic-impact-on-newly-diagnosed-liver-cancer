"""Control chart limits, special-cause rules and the quality improvement document."""
import pytest

from plc import charts, config, spc

LIMITS = spc.Limits(centre=10, sigma=2, lower=4, upper=16)


def points(values, rule):
    return [list(s.points) for s in spc.signals(values, LIMITS) if s.rule == rule]


def test_limits_match_hand_calculation():
    c = spc.c_chart([4, 4, 4])
    assert (c.centre, c.sigma, c.lower, c.upper) == (4, 2, 0, 10)  # the lower limit cannot be negative
    xmr = spc.individuals_chart([10, 12, 9, 11])  # moving ranges 2, 3, 2
    assert xmr.centre == 10.5 and xmr.upper == pytest.approx(10.5 + 2.66 * 7 / 3, abs=0.01)


def test_a_point_on_a_limit_is_not_outside_it():
    assert points([10, 17, 3, 16, 4], "outside") == [[1], [2]]


def test_shift_needs_eight_and_skips_points_on_the_centre_line():
    assert points([11] * 7, "shift") == []
    assert points([11] * 8, "shift") == [list(range(8))]
    assert points([11] * 4 + [10] + [11] * 4, "shift") == [[0, 1, 2, 3, 5, 6, 7, 8]]
    assert points([11] * 4 + [9] + [11] * 4, "shift") == []


def test_trend_needs_six_and_counts_repeats_once():
    assert points([5, 6, 7, 8, 9], "trend") == []
    assert points([5, 6, 7, 8, 9, 11], "trend") == [list(range(6))]
    assert points([11, 9, 8, 7, 6, 5], "trend") == [list(range(6))]
    assert points([5, 6, 7, 7, 8, 9, 11], "trend") == [[0, 1, 2, 4, 5, 6]]


def test_two_of_three_must_be_on_the_same_side():
    assert points([15, 10, 15], "two_of_three") == [[0, 2]]
    assert points([15, 10, 10, 15], "two_of_three") == []
    assert points([15, 10, 5], "two_of_three") == []


def test_fifteen_points_close_to_the_centre_are_flagged():
    assert points(([10, 11, 9] * 5)[:14], "hugging") == []
    assert points([10, 11, 9] * 5, "hugging") == [list(range(15))]


def test_study_chart(study):
    counts = spc.monthly_counts(study)
    assert (counts.iloc[:12].sum(), counts.iloc[12:].sum()) == (266, 184)
    assert (counts.index[0], counts.index[12], counts.index[-1]) == ("Mar 2019", "Mar 2020", "Feb 2021")
    limits = spc.c_chart(counts.iloc[: spc.BASELINE])
    assert (round(limits.centre, 2), round(limits.lower, 2), round(limits.upper, 2)) == (22.17, 8.04, 36.29)
    found = spc.signals(counts, limits)
    assert [spc.describe(s, counts) for s in found] == [
        "May 2020: 8 referrals, below the lower limit.",
        "Dec 2020: 8 referrals, below the lower limit.",
        "11 months in a row below the centre line, Mar 2020 to Jan 2021.",
        "Two of three months more than two sigma below the centre: Mar 2020 (9), May 2020 (8).",
    ]
    assert min(spc.flagged(found)) >= spc.BASELINE  # the baseline year itself shows no signal


def test_document_results_are_up_to_date():
    assert spc.main(["--check"]) == 0


def test_a_month_with_a_small_count_is_not_charted(clean):
    first = clean.index[(clean["Cohort"] == config.PRE) & (clean["Month_Order"] == 1)]
    frame = clean.drop(first[2:])  # leaves two referrals in that month
    assert not spc.can_show(spc.monthly_counts(frame))
    assert spc.markdown(frame) == "Not shown: at least one month has 1-4 referrals.\n"


def test_chart_marks_signals_by_shape(study):
    counts = spc.monthly_counts(study)
    traces = charts.control_chart(counts).data
    before, during = traces[1:3]
    assert set(before.marker.symbol) == {"circle"}
    assert during.marker.symbol[0] == "diamond" and during.marker.symbol[-1] == "circle"
    legend = {t.name: t.marker.symbol for t in traces if t.showlegend is not False}
    assert legend == {config.PRE: "circle", config.PAN: "circle", "Diamond: part of a signal": "diamond"}


def test_improvement_material_is_labelled():
    text = spc.DOC.read_text(encoding="utf-8")
    assert "No improvement work has been carried out" in text and "**FICTIONAL.**" in text
    assert text.count("*Not run.*") == 3  # Do, Study and Act carry no results
    assert "```mermaid" in text
