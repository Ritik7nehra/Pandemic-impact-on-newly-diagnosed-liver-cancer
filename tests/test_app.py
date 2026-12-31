"""Headless dashboard checks, including the defects found in the first version."""
import json

import pytest
from streamlit.testing.v1 import AppTest

from plc import config, synthetic


def run_app(**session):
    app = AppTest.from_file(str(config.ROOT / "app.py"), default_timeout=120)
    app.run()
    for key, value in session.items():
        app.multiselect(key=key).set_value(value)
    if session:
        app.run()
    assert not app.exception
    return app


def sidebar_text(app):
    return " ".join(c.value for c in app.sidebar.caption)


def test_default_view_includes_every_record():
    """Version 1 dropped all records without an etiology, which removed every ICC patient."""
    app = run_app()
    assert "Showing **450** of **450** records" in sidebar_text(app)
    assert "Not recorded" in app.multiselect(key="Etiology").options


def test_icc_patients_can_be_viewed_alone():
    app = run_app(Cancer_Type_Simple=["ICC"])
    assert "Showing **140** of **450** records" in sidebar_text(app)


@pytest.mark.parametrize("key, value", [("Cohort", [config.PRE]), ("Gender", ["F"]), ("Cancer_Type_Simple", ["HCC"])])
def test_narrow_filters_do_not_break_the_page(key, value):
    run_app(**{key: value})


def test_small_selection_shows_nothing():
    app = run_app(Age_Group=["<50"], Gender=["F"])
    assert any("Fewer than" in w.value for w in app.warning)
    assert not app.tabs


def test_row_level_data_is_off_by_default(study):
    app = run_app()
    for frame in app.dataframe:
        assert "Survival_fromMDM" not in frame.value.columns
        assert len(frame.value) < len(study)


def test_runs_on_synthetic_data(tmp_path, monkeypatch):
    path = tmp_path / "synthetic.csv"
    synthetic.generate(300, seed=3).to_csv(path, index=False)
    monkeypatch.setenv("PLC_DATA_PATH", str(path))
    app = run_app()
    assert "Showing **300** of **300** records" in sidebar_text(app)
    assert any("not the study results" in i.value for i in app.info)


def test_quality_improvement_tab_ignores_filters():
    app = run_app(Cancer_Type_Simple=["ICC"])
    assert "Quality improvement" in [tab.label for tab in app.tabs]
    text = " ".join(m.value for m in app.markdown)
    assert "11 months in a row below the centre line, Mar 2020 to Jan 2021." in text


def chart(app, title):
    """The Plotly specification of the chart with this title."""
    for element in app.get("plotly_chart"):
        spec = json.loads(element.proto.spec)
        if spec["layout"]["title"]["text"].endswith(title):
            return spec
    raise AssertionError(f"no chart titled {title}")


def test_referrals_are_monthly_only_while_no_record_is_filtered_out():
    """A month of one cancer type, taken from the month for everyone, would give a small count for the other."""
    assert len(chart(run_app(), "Did monthly referrals change?")["data"][0]["x"]) == 12
    for filtered in (run_app(Cancer_Type_Simple=["HCC"]), run_app(Gender=["M"])):
        assert chart(filtered, "Did quarterly referrals change?")["data"][0]["x"] == list(config.WINDOW_QUARTERS)


def test_cirrhosis_is_charted_for_hcc_where_it_is_recorded():
    """The field is recorded for HCC, so it is charted for HCC and not over all records."""
    spec = chart(run_app(), "Did the share with cirrhosis change? (HCC)")
    for trace in spec["data"]:
        assert "Cirrhosis" in trace["y"] and "Not recorded" not in trace["y"]
    assert len(spec["data"]) == 2
