"""The notebook runs, and no output (which could hold data) is committed with it."""
import json

from plc import config

NOTEBOOK = config.ROOT / "liver_cancer_eda.ipynb"


def _code_cells():
    return [cell for cell in json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"] if cell["cell_type"] == "code"]


def test_notebook_has_no_saved_output():
    assert all(cell["outputs"] == [] and cell["execution_count"] is None for cell in _code_cells())


def test_notebook_code_runs(monkeypatch):
    monkeypatch.chdir(config.ROOT)
    monkeypatch.setattr("sys.path", list(__import__("sys").path))
    namespace: dict = {}
    for cell in _code_cells():
        exec(compile("".join(cell["source"]), str(NOTEBOOK), "exec"), namespace)
