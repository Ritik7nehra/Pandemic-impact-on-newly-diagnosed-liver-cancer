import numpy as np
import pandas as pd
import pytest

from plc import config, metrics, privacy

PRE, PAN = config.PRE, config.PAN


def test_every_metric_is_computed_for_its_populations(table):
    computed = set(zip(table["metric_id"], table["population"], strict=True))
    declared = {(m.metric_id, p) for m in metrics.CATALOGUE for p in m.populations}
    assert computed == declared


def test_referrals_add_up(clean, table):
    for cohort in config.COHORTS:
        parts = sum(metrics.get(table, "M01", pop, cohort)["value"] for pop in config.CANCER_TYPES)
        assert parts == metrics.get(table, "M01", "All PLC", cohort)["value"] == (clean["Cohort"] == cohort).sum()


def test_presentation_shares_total_100(table):
    for pop in config.POPULATIONS:
        for cohort in config.COHORTS:
            total = sum(metrics.get(table, m, pop, cohort)["value"] for m in ("M02", "M03", "M04"))
            assert total == pytest.approx(100)


def cell(metric_id, cohort, numerator, denominator):
    return {
        "metric_id": metric_id, "population": "ICC", "cohort": cohort, "value": 1.0, "ci_low": 0.0, "ci_high": 2.0,
        "numerator": numerator, "denominator": denominator, "p_value": np.nan, "p_holm": np.nan, "suppressed": False,
    }


@pytest.mark.parametrize("numerator, denominator, hidden", [(0, 60, False), (4, 60, True), (5, 60, False), (57, 60, True), (60, 60, False)])
def test_small_cells_and_small_complements_are_hidden(numerator, denominator, hidden):
    out = privacy.suppress_metrics(pd.DataFrame([cell("M11", PRE, numerator, denominator)]))
    assert bool(out.loc[0, "suppressed"]) is hidden
    assert np.isnan(out.loc[0, "value"]) == hidden


def test_second_cell_is_hidden_so_the_first_cannot_be_subtracted():
    rows = [cell("M02", PAN, 50, 64), cell("M03", PAN, 1, 64), cell("M04", PAN, 13, 64), cell("M02", metrics.CHANGE, np.nan, np.nan)]
    out = privacy.suppress_metrics(pd.DataFrame(rows)).set_index(["metric_id", "cohort"])
    assert out.loc[("M03", PAN), "suppressed"] and out.loc[("M04", PAN), "suppressed"]
    assert not out.loc[("M02", PAN), "suppressed"]


def test_change_row_is_hidden_when_a_cohort_is():
    rows = [cell("M11", PRE, 1, 190), cell("M11", PAN, 5, 120), cell("M11", metrics.CHANGE, np.nan, np.nan)]
    out = privacy.suppress_metrics(pd.DataFrame(rows))
    assert out["suppressed"].tolist() == [True, False, True]
    assert np.isnan(out.loc[2, "value"])


def test_suppressed_counts_hide_two_cells_per_row():
    out = privacy.suppress_counts(pd.DataFrame({"a": [50], "b": [2], "c": [9]}))
    assert out["a"].iloc[0] == 50 and out[["b", "c"]].isna().all().all()


@pytest.mark.parametrize("cancer", [None, "HCC", "ICC"])
@pytest.mark.parametrize("data", ["clean", "study"])
def test_distribution_never_reports_a_small_count(request, data, cancer):
    frame = request.getfixturevalue(data)
    if cancer:
        frame = frame[frame["Cancer_Type_Simple"] == cancer]
    totals = frame["Cohort"].value_counts()
    columns = [c for c in frame.columns if frame[c].nunique() <= 25]
    assert {"PS", "ICC_TNM_Stage", "Treatment_Category", "Etiology"} <= set(columns)
    for column in columns:
        out = privacy.distribution(frame, column)
        assert not out["Cases"].between(1, config.SMALL_CELL - 1).any(), column
        # The bar for hidden categories is a count too: its share of the cohort gives it away.
        pooled = out[out["Category"] == "Suppressed (small counts)"]
        counts = (pooled["Percent"].to_numpy(float) * totals.reindex(pooled["Cohort"]).to_numpy(float) / 100).round()
        assert (counts >= config.SMALL_CELL).all(), column
        assert out.groupby("Cohort")["Percent"].sum().tolist() == pytest.approx([100] * out["Cohort"].nunique()), column


def test_hidden_cells_never_add_up_to_a_small_count():
    out = privacy.suppress_counts(pd.DataFrame({"a": [50], "b": [2], "c": [1], "d": [9]}))
    assert out["a"].iloc[0] == 50 and out[["b", "c", "d"]].isna().all().all()


def test_a_cohort_that_is_small_altogether_shows_no_bar():
    df = pd.DataFrame({"Cohort": [config.PRE] * 20 + [config.PAN] * 3, "x": ["a"] * 20 + ["a", "b", "b"]})
    out = privacy.distribution(df, "x")
    assert list(out["Cohort"].unique()) == [config.PRE]


def worked_out(equations: list[tuple[dict, float]], unknown: list) -> set:
    """Which unknowns the published sums pin to one value: those whose unit vector lies in their row space."""
    if not unknown or not equations:
        return set()
    system = np.array([[terms.get(name, 0.0) for name in unknown] for terms, _ in equations], dtype=float)
    rank = np.linalg.matrix_rank(system)
    return {name for i, name in enumerate(unknown) if np.linalg.matrix_rank(np.vstack([system, np.eye(len(unknown))[i]])) == rank}


def small_counts_given_away(parts: np.ndarray, part_shown: np.ndarray, total_shown: np.ndarray) -> list:
    """Publish each part's row, the total row and every row sum. Return the hidden small cells a reader can solve for."""
    total = parts.sum(axis=0)
    rows = list(range(len(parts)))
    unknown = [(r, c) for r in rows for c in range(parts.shape[1]) if np.isnan(part_shown[r, c])]
    unknown += [("total", c) for c in range(parts.shape[1]) if np.isnan(total_shown[c])]
    hidden = set(unknown)
    equations = []
    for r in rows:
        equations.append(({(r, c): 1 for c in range(parts.shape[1]) if (r, c) in hidden}, 0))
    equations.append(({("total", c): 1 for c in range(parts.shape[1]) if ("total", c) in hidden}, 0))
    for c in range(parts.shape[1]):  # the total is the sum of the parts
        terms = {(r, c): 1 for r in rows if (r, c) in hidden}
        if ("total", c) in hidden:
            terms[("total", c)] = -1
        equations.append((terms, 0))
    true = {(r, c): parts[r, c] for r in rows for c in range(parts.shape[1])} | {("total", c): total[c] for c in range(parts.shape[1])}
    return sorted((name for name in worked_out(equations, unknown) if 0 < true[name] < config.SMALL_CELL), key=str)


def test_the_audit_itself_notices_a_total_that_gives_a_count_away():
    parts = np.array([[27, 44, 36], [2, 18, 41]])
    part_shown = privacy.suppress_counts(pd.DataFrame(parts)).to_numpy(float)
    assert small_counts_given_away(parts, part_shown, parts.sum(axis=0).astype(float))


def test_a_total_never_gives_away_a_hidden_count_of_one_cancer_type():
    rng = np.random.default_rng(config.SEED)
    for _ in range(600):
        columns = int(rng.integers(2, 7))
        parts = np.where(rng.random((2, columns)) < 0.5, rng.integers(0, 6, (2, columns)), rng.integers(5, 60, (2, columns)))
        parts = parts[:, parts.sum(axis=0) > 0]
        if parts.shape[1] < 2 or (parts.sum(axis=1) < config.MIN_GROUP).any():
            continue  # a selection this small shows nothing
        frame = pd.DataFrame(parts)
        part_shown = privacy.suppress_counts(frame).to_numpy(float)
        total_shown = privacy.suppress_total(frame).to_numpy(float)
        assert small_counts_given_away(parts, part_shown, total_shown) == [], parts.tolist()


def test_no_chart_over_all_records_gives_away_a_count_for_one_cancer_type(study):
    columns = [c for c in study.columns if study[c].nunique() <= 25 and c != "Cancer_Type_Simple"]
    for column in columns:
        values = study[column].astype("string").fillna("Not recorded")
        levels = sorted(values.unique())
        for cohort in config.COHORTS:
            def shown(frame, cohort=cohort, column=column, levels=levels):
                out = privacy.distribution(frame, column)
                found = out[(out["Cohort"] == cohort) & out["Cases"].notna()].set_index("Category")["Cases"]
                true = frame.loc[frame["Cohort"] == cohort, column].astype("string").fillna("Not recorded").value_counts()
                return [float(found[v]) if v in found else (0.0 if v not in true else np.nan) for v in levels]

            here = study[study["Cohort"] == cohort]
            parts = pd.crosstab(here["Cancer_Type_Simple"], values[study["Cohort"] == cohort]).reindex(columns=levels, fill_value=0).to_numpy()
            part_shown = np.array([shown(study[study["Cancer_Type_Simple"] == kind]) for kind in config.CANCER_TYPES])
            assert small_counts_given_away(parts, part_shown, np.array(shown(study))) == [], (column, cohort)


def test_no_metric_over_all_records_is_shown_while_one_cancer_type_alone_is_hidden(table):
    safe = privacy.suppress_metrics(table)
    counted = safe[(safe["cohort"] != metrics.CHANGE) & table["numerator"].notna()]
    for key, cells in counted.groupby(["metric_id", "cohort"]):
        if len(cells) == 3:
            assert cells["suppressed"].sum() != 1, key


# For each charted field that a metric also reports: the metric, the categories it counts and who it covers.
REPORTED = {
    "Mode_Presentation": (("Symptomatic", "Surveillance", "Incidental"), {"M02": ("Symptomatic",), "M03": ("Surveillance",), "M04": ("Incidental",)}, config.POPULATIONS),
    "Treatment_Category": (tuple(c for c in config.TREATMENT_CATEGORIES if c != "Not recorded"), {"M12": ("Curative intent",), "M13": ("Supportive care",)}, config.POPULATIONS),
    "HCC_BCLC_Stage": (("0-A", "B", "C", "D"), {"M08": ("C", "D")}, ("HCC",)),
    "PS": (("0", "1", "2", "3", "4"), {"M24": ("0", "1")}, config.POPULATIONS),
    "Gender": (("F", "M"), {"M25": ("M",)}, config.POPULATIONS),
}


def solvable_from_chart_and_metrics(column: str, parts: np.ndarray) -> list:
    """Publish one cohort as the app does, chart and metrics together. Return the small cells a reader can solve for."""
    categories, reported, populations = REPORTED[column]
    kinds = [p for p in populations if p != "All PLC"] or list(config.CANCER_TYPES)
    true = {kind: dict(zip(categories, (int(v) for v in row), strict=True)) for kind, row in zip(kinds, parts, strict=False)}
    frame = pd.DataFrame(parts[: len(kinds)], index=kinds, columns=list(categories))
    splits = privacy.REPORTED_SETS[column]
    views = dict(zip(kinds, privacy.suppress_counts(frame, splits=splits).to_numpy(float), strict=True))
    if "All PLC" in populations:
        views["All PLC"] = privacy.suppress_total(frame, splits=splits).to_numpy(float)

    rows = []
    for population in populations:
        here = frame.sum(axis=0) if population == "All PLC" else frame.loc[population]
        for metric_id, counted in reported.items():
            k, n = float(here[list(counted)].sum()), float(here.sum())
            rows.append({"metric_id": metric_id, "population": population, "cohort": "Pandemic", "value": k / n * 100,
                         "ci_low": 0.0, "ci_high": 0.0, "numerator": k, "denominator": n, "p_value": np.nan, "p_holm": np.nan, "suppressed": False})
    published = privacy.suppress_metrics(pd.DataFrame(rows))

    def terms(population, names, sign=1):
        members = kinds if population == "All PLC" else [population]
        return {(kind, c): sign for kind in members for c in names}

    equations = [(terms(p, categories), 0) for p in views]  # every view states its total
    for population, shown in views.items():
        equations += [(terms(population, [c]), 0) for c, v in zip(categories, shown, strict=True) if not np.isnan(v)]
        hidden = [c for c, v in zip(categories, shown, strict=True) if np.isnan(v)]
        equations.append((terms(population, hidden), 0))  # the pooled bar
    for row in published[~published["suppressed"]].itertuples():
        equations.append((terms(row.population, reported[row.metric_id]), 0))

    unknown = [(kind, c) for kind in kinds for c in categories]
    found = worked_out(equations, unknown)
    return sorted((name for name in found if 0 < true[name[0]][name[1]] < config.SMALL_CELL), key=str)


@pytest.mark.parametrize("column", REPORTED)
def test_a_chart_and_the_metrics_together_never_give_away_a_small_count(column):
    categories = REPORTED[column][0]
    rng = np.random.default_rng(config.SEED)
    checked = 0
    while checked < 600:
        parts = np.where(rng.random((2, len(categories))) < 0.4, rng.integers(0, 6, (2, len(categories))), rng.integers(5, 60, (2, len(categories))))
        if (parts.sum(axis=1) < config.MIN_GROUP).any():
            continue  # a selection this small shows nothing
        checked += 1
        assert solvable_from_chart_and_metrics(column, parts) == [], parts.tolist()


def test_the_study_treatment_chart_does_not_give_back_what_the_curative_share_states(study):
    icc = study[(study["Cancer_Type_Simple"] == "ICC") & study["Treatment_grps"].notna()]
    shown = privacy.distribution(icc, "Treatment_Category")
    visible = set(shown.loc[shown["Cases"].notna(), "Category"])
    assert "Curative intent" in visible and "Locoregional therapy" not in visible


def test_a_missing_value_cell_is_never_the_cover_for_a_small_count():
    """How many records lack a field is published, so hiding that cell protects nothing."""
    shown = privacy.suppress_counts(pd.DataFrame({"a": [2], "b": [31], "c": [11], "Unknown": [7]}))
    assert shown.isna().iloc[0].to_dict() == {"a": True, "b": False, "c": True, "Unknown": False}


def test_a_small_missing_value_cell_is_still_covered():
    """So the bars still add to 100%."""
    shown = privacy.suppress_counts(pd.DataFrame({"a": [40], "b": [17], "Unknown": [2]}))
    assert shown.isna().iloc[0].to_dict() == {"a": False, "b": True, "Unknown": True}


def test_a_missing_value_cell_is_cover_of_last_resort():
    shown = privacy.suppress_counts(pd.DataFrame({"a": [2], "Not recorded": [60]}))
    assert shown.isna().iloc[0].to_dict() == {"a": True, "Not recorded": True}



def test_knowing_how_many_are_missing_gives_no_other_small_count_away():
    """The data quality report states the missing counts, so the audit treats them as known."""
    rng = np.random.default_rng(config.SEED)
    checked = 0
    for _ in range(1500):
        columns = int(rng.integers(3, 7))
        parts = np.where(rng.random((2, columns)) < 0.5, rng.integers(0, 6, (2, columns)), rng.integers(5, 60, (2, columns)))
        parts = parts[:, parts.sum(axis=0) > 0]
        recorded = parts[:, :-1]  # the last column stands for the missing values
        if recorded.shape[1] < 2 or (recorded.sum(axis=1) < config.MIN_GROUP).any() or ((recorded > 0).sum(axis=1) < 2).any():
            continue  # with one recorded category, the total less the missing values is that count
        frame = pd.DataFrame(parts, columns=[*range(recorded.shape[1]), "Unknown"])
        part_shown = np.array(privacy.suppress_counts(frame), dtype=float)
        total_shown = np.array(privacy.suppress_total(frame), dtype=float)
        part_shown[:, -1], total_shown[-1] = parts[:, -1], parts[:, -1].sum()
        assert small_counts_given_away(parts, part_shown, total_shown) == [], parts.tolist()
        checked += 1
    assert checked > 500
