"""The traceability table must not name tests, metrics or requirements that do not exist."""
import ast
import re
from pathlib import Path

from plc import config, metrics

DOCS = config.ROOT / "docs"


def _test_names() -> set[str]:
    names = set()
    for path in Path(__file__).parent.glob("test_*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names |= {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")}
    return names


def test_every_requirement_is_traced():
    requirements = set(re.findall(r"^\| (REQ-\d+) \|", (DOCS / "requirements.md").read_text(encoding="utf-8"), re.MULTILINE))
    traced = set(re.findall(r"^\| (REQ-\d+) ", (DOCS / "traceability.md").read_text(encoding="utf-8"), re.MULTILINE))
    assert requirements and requirements == traced


def test_traced_tests_and_metrics_exist():
    text = (DOCS / "traceability.md").read_text(encoding="utf-8")
    assert set(re.findall(r"`(test_\w+)`", text)) <= _test_names()
    assert set(re.findall(r"\bM\d\d\b", text)) <= set(metrics.BY_ID)
