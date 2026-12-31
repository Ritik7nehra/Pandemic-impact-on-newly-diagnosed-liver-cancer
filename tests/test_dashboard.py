"""The interactive page: aggregates only, self-contained, and no small count that can be solved for."""
import json
import re

import numpy as np
import pandas as pd
import pytest

import generate_static_dashboard as generator
from plc import config, metrics, page, privacy, publication, quality, synthetic, transform

ALL, HCC, ICC = config.POPULATIONS
# Metrics the page states that count categories of one of its charts.
COUNTED = {
    "M02": ("presentation", ("Symptomatic",)),
    "M03": ("presentation", ("Surveillance",)),
    "M04": ("presentation", ("Incidental",)),
    "M12": ("treatment", ("Curative intent",)),
    "M13": ("treatment", ("Supportive care",)),
    "M15": ("adherence", ("Consistent",)),
    "M24": ("fitness", ("0", "1")),
    "M25": ("gender", ("Male",)),
    "M26": ("cirrhosis", ("Cirrhosis",)),
}
STAGE = {HCC: ("bclc", ("C", "D")), ICC: ("tnm", ("IV",))}  # M08
# Charts whose missing-value count the data quality report gives for each cancer type, over both periods.
REPORTED_MISSING = {
    "size": ("Size", "Unknown"), "bclc": ("HCC_BCLC_Stage", "Not recorded"), "tnm": ("ICC_TNM_Stage", "Not recorded"),
    "programme": ("Surveillance_programme", "Not recorded"), "fitness": ("PS", "Not recorded"),
    "etiology": ("Etiology", "Not recorded"), "cirrhosis": ("Cirrhosis", "Not recorded"),
}
# The chart each of the paper's count tables shares records with.
COMPARED = {
    "Mode_Presentation": "presentation", "HCC_BCLC_Stage": "bclc", "ICC_TNM_Stage": "tnm", "Surveillance_programme": "programme",
    "Surveillance_effectiveness": "adherence", "Mode_of_surveillance_detection": "detection", "Type_of_incidental_finding": "incidental",
    "Treatment_grps": "treatment", "Gender": "gender", "PS": "fitness", "Etiology": "etiology", "Cirrhosis": "cirrhosis",
}


@pytest.fixture(scope="module")
def data(study):
    return page.payload(study)


@pytest.fixture(scope="module")
def html(data):
    return generator.assemble(data)


def embedded(html: str) -> dict:
    return json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', html, re.S).group(1))


def test_the_page_loads_nothing_from_anywhere_else(html):
    assert not re.search(r"<(script|img|iframe|link|source)[^>]+(src|href)\s*=", html, re.I)
    assert not re.search(r"url\(|@import|\bfetch\(|XMLHttpRequest|WebSocket|sendBeacon", html)


def test_every_placeholder_was_filled_and_the_data_reads_back(html, data):
    assert not re.search(r"/\*(STYLE|SCRIPT|DATA)\*/|<!--FINDINGS-->", html)
    assert embedded(html) == data


def test_the_committed_page_matches_the_code(html):
    committed = (config.ROOT / "static_dashboard.html").read_text(encoding="utf-8")

    def parts(text):
        return re.sub(r'(id="data">).*?(</script>)', r"\1\2", text, flags=re.S), embedded(text)

    frame, numbers = parts(committed)
    fresh_frame, fresh_numbers = parts(html)
    assert frame == fresh_frame, "run python generate_static_dashboard.py"
    assert_close(numbers, fresh_numbers)


def assert_close(left, right, path="data"):
    """Equal, allowing the last digit of a fitted number to differ between machines."""
    if isinstance(left, dict):
        assert left.keys() == right.keys(), path
        for key in left:
            assert_close(left[key], right[key], f"{path}.{key}")
    elif isinstance(left, list):
        assert len(left) == len(right), path
        for index, (a, b) in enumerate(zip(left, right, strict=True)):
            assert_close(a, b, f"{path}[{index}]")
    elif isinstance(left, float) or isinstance(right, float):
        assert left == pytest.approx(right, rel=1e-2, abs=1e-2), path
    else:
        assert left == right, path


def test_no_count_in_the_page_is_small(data):
    small = range(1, config.SMALL_CELL)
    for population, charts in data["breakdowns"].items():
        for key, chart in charts.items():
            for period in page.KEYS.values():
                found = [cell["n"] for cell in chart[period]["cells"]] + [chart[period]["total"]]
                assert not [n for n in found if n in small], (population, key, period)
    for series in (data["time"]["monthly"], data["time"]["quarterly"]):
        for periods in series.values():
            for values in periods.values():
                assert not [v for v in values if v in small]
    for curves in data["survival"].values():
        for points in curves.values():
            assert all(point["atRisk"] >= config.SMALL_CELL for point in points)


def test_the_curve_for_all_records_does_not_give_away_a_small_number_at_risk(data):
    at_risk = {p: {k: {point["month"]: point["atRisk"] for point in points} for k, points in curves.items()} for p, curves in data["survival"].items()}
    for period in page.KEYS.values():
        for month, total in at_risk[ALL][period].items():
            for one, other in ((HCC, ICC), (ICC, HCC)):
                if month in at_risk[one][period]:
                    rest = total - at_risk[one][period][month]
                    assert not 0 < rest < config.SMALL_CELL, (period, month, other)


def test_the_cards_and_table_state_the_same_numbers_as_the_metrics(data, study_table):
    safe = privacy.suppress_metrics(study_table)
    for row in data["metrics"]:
        for key, cohort in (("pre", config.PRE), ("post", config.PAN), ("change", metrics.CHANGE)):
            if row[key] is None:
                continue
            source = metrics.get(safe, row["id"], row["population"], cohort)
            assert not source["suppressed"]
            assert row[key]["value"] == pytest.approx(float(source["value"]), abs=1e-4), (row["id"], row["population"], cohort)


def test_hidden_metrics_carry_no_value(data):
    hidden = [row for row in data["metrics"] if row["hidden"]]
    assert hidden  # the study data has some
    assert all(row["change"] is None and row["p"] is None and row["pHolm"] is None for row in hidden)


def labels(values: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(values):
        values = values.astype("Int64")
    return values.astype("string").fillna("Not recorded")


def comparison_cells(comparison: pd.DataFrame, derived: pd.DataFrame, cells: dict, truth: list) -> list:
    """Add the paper's own categories as cells. Returns how each table adds up to what the page charts."""
    variables = {v.key: v for v in page.VARIABLES}
    sums = []
    tables = comparison[comparison["measure"].str.startswith("count:")][["population", "measure"]].drop_duplicates()
    for kind, measure in tables.itertuples(index=False):
        column = measure.partition(":")[2]
        route = publication.APPLIES_TO.get(column)
        everyone = derived[derived["Cancer_Type_Simple"] == kind]
        for cohort in config.COHORTS:
            frame = everyone[everyone["Cohort"] == cohort]
            routed = frame[frame["Mode_Presentation"] == route] if route else frame
            table = []
            for level in sorted(set(labels(everyone[column]))):
                cell = ("paper " + column, kind, cohort, level)
                cells[cell] = len(truth)
                truth.append(int((labels(routed[column]) == level).sum()))
                table.append(cell)
            # The table adds up to everyone of that type, or everyone who came by its route.
            whole = [c for c in cells if c[:3] == ("presentation", kind, cohort) and (route is None or c[3] == route)]
            sums.append((table, whole))
            variable = variables.get(COMPARED.get(column))
            if variable is None:
                continue
            charted = page._frame(derived, variable, kind)
            pairs = set(zip(labels(everyone[column]), labels(everyone[variable.column]), strict=True))
            for chart_cell in [c for c in cells if c[:3] == (variable.key, kind, cohort)]:
                same = [("paper " + column, kind, cohort, level) for level, category in pairs if category == chart_cell[3]]
                extra = sum(truth[cells[c]] for c in same) - truth[cells[chart_cell]]
                others = [chart_cell]
                if extra:  # recorded for someone the chart leaves out, such as a scan result outside the programme
                    assert len(charted) < len(everyone)
                    others.append(("outside " + column, kind, cohort, chart_cell[3]))
                    cells[others[-1]] = len(truth)
                    truth.append(int(extra))
                sums.append((same, others))
    return sums


def solvable_small_counts(data: dict, records, comparison: pd.DataFrame | None = None) -> tuple[int, list]:
    """Every bar, total, pooled bar, metric share and missing-value share is a sum of the same cells.

    With `comparison`, the counts from the published paper that the repository states are added to them.
    Returns how many cells are small, and which of them can be solved for. Counts of missing values are
    left out of the second: they are published as data quality.
    """
    derived = page._derived(records)
    variables = {v.key: v for v in page.VARIABLES}
    cells, truth = {}, []
    for variable in page.VARIABLES:
        everyone = page._frame(derived, variable, ALL)[variable.column].astype("string").fillna("Not recorded")
        for kind in [variable.only] if variable.only else list(config.CANCER_TYPES):
            frame = page._frame(derived, variable, kind)
            values = frame[variable.column].astype("string").fillna("Not recorded")
            for cohort in config.COHORTS:
                for category in sorted(set(everyone)):
                    cells[(variable.key, kind, cohort, category)] = len(truth)
                    truth.append(int(((frame["Cohort"] == cohort) & (values == category)).sum()))
    sums = [] if comparison is None else comparison_cells(comparison, derived, cells, truth)
    truth = np.array(truth, float)
    equations = []

    def terms(key, kinds, cohort, categories=None):
        return [(cell, 1) for cell in cells if cell[0] == key and cell[1] in kinds and cell[2] == cohort and (categories is None or cell[3] in categories)]

    def state(weighted, value):
        row = np.zeros(len(truth))
        for cell, weight in weighted:
            row[cells[cell]] += weight
        assert abs(row @ truth - value) < 0.5, (weighted[:3], value)  # the audit must model the page correctly
        equations.append(row)

    def kinds_of(key, population):
        only = variables[key].only
        return [only] if only else list(config.CANCER_TYPES) if population == ALL else [population]

    for population, charts in data["breakdowns"].items():
        for key, chart in charts.items():
            kinds = kinds_of(key, population)
            for cohort, period in page.KEYS.items():
                part, hidden = chart[period], []
                for category, cell in zip(chart["categories"], part["cells"], strict=True):
                    if cell["n"] is None:
                        hidden.append(category)
                    else:
                        state(terms(key, kinds, cohort, {category}), cell["n"])
                if part["total"] is not None:
                    state(terms(key, kinds, cohort), part["total"])
                if part["rest"] is not None:
                    state(terms(key, kinds, cohort, set(hidden)), round(part["rest"] * part["total"] / 100))

    for row in data["metrics"]:
        counted = STAGE.get(row["population"]) if row["id"] == "M08" else COUNTED.get(row["id"])
        if not counted:
            continue
        key, categories = counted
        if variables[key].only and row["population"] != variables[key].only:
            continue
        for cohort, period in page.KEYS.items():
            if row[period] is None:
                continue
            frame = page._frame(derived, variables[key], row["population"])
            recorded = frame.loc[frame["Cohort"] == cohort, variables[key].column].notna().sum()
            state(terms(key, kinds_of(key, row["population"]), cohort, set(categories)), round(row[period]["value"] * recorded / 100))

    missing = quality.missingness(records).set_index("column")
    for key, (column, label) in REPORTED_MISSING.items():
        for kind in kinds_of(key, ALL):
            found = terms(key, [kind], config.PRE, {label}) + terms(key, [kind], config.PAN, {label})
            if found:
                state(found, round(missing.loc[column, kind] * (records["Cancer_Type_Simple"] == kind).sum() / 100))

    # The charts of tests and findings add up to the number found that way.
    for key, route in (("detection", "Surveillance"), ("incidental", "Incidental")):
        for cohort in config.COHORTS:
            state(terms(key, [HCC], cohort) + [(("presentation", HCC, cohort, route), -1)], 0)

    for parts, whole in sums:
        state([(cell, 1) for cell in parts] + [(cell, -1) for cell in whole], 0)
    if comparison is not None:
        for cell in [c for c in cells if c[0].startswith("paper ") and c[3] == "Not recorded"]:
            state([(cell, 1)], truth[cells[cell]])  # more than the data quality report says, so no kinder
        for row in comparison[comparison["published"] != publication.HIDDEN].itertuples():
            if row.measure.startswith("count:"):
                counted = [("paper " + row.measure[6:], row.population, row.cohort, level) for level in row.level.split("|")]
                state([(cell, 1) for cell in counted], sum(truth[cells[cell]] for cell in counted))

    stated = np.array(equations)
    rank = np.linalg.matrix_rank(stated)
    solvable = [
        cell for cell, i in cells.items()
        if 0 < truth[i] < config.SMALL_CELL and cell[3] not in privacy.MISSING and not cell[0].startswith("outside ")
        and np.linalg.matrix_rank(np.vstack([stated, np.eye(len(truth))[i]])) == rank
    ]
    return int(((truth > 0) & (truth < config.SMALL_CELL)).sum()), solvable


def test_nothing_published_together_solves_for_a_small_count(data, study):
    comparison = pd.read_csv(publication.PUBLISHED_PATH, dtype={"level": str, "published": str}, keep_default_na=False)
    small, solvable = solvable_small_counts(data, study, comparison)
    assert small > 0
    assert solvable == []


@pytest.mark.parametrize(("rows", "seed"), [(400, 7), (400, 11), (250, 3), (150, 5)])
def test_a_page_from_made_up_records_solves_for_no_small_count(rows, seed):
    records = transform.prepare_dataframe(synthetic.generate(rows=rows, seed=seed))
    payload = page.payload(records)
    generator.assemble(payload)  # a smaller file must still build
    assert solvable_small_counts(payload, records)[1] == []
