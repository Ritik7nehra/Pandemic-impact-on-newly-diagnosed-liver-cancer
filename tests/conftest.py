import pytest

from plc import metrics, synthetic, transform


@pytest.fixture(scope="session")
def raw():
    return synthetic.generate(rows=400, seed=7)


@pytest.fixture(scope="session")
def clean(raw):
    return transform.prepare_dataframe(raw)


@pytest.fixture(scope="session")
def table(clean):
    return metrics.compute(clean)


@pytest.fixture(scope="session")
def study():
    return transform.load_analysis_frame()


@pytest.fixture(scope="session")
def study_table(study):
    return metrics.compute(study)
