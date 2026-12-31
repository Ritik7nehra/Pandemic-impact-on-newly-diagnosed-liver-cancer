"""The README must not claim evidence that is not in the repository."""
import re

from plc import config

README = (config.ROOT / "README.md").read_text(encoding="utf-8")
STATUSES = {"Verified", "Simulated", "Untested"}


def _local_links(text: str) -> list[str]:
    return [t.split("#")[0] for t in re.findall(r"\]\(([^)\s]+)\)", text) if not t.startswith(("http", "#"))]


def _skill_rows() -> list[list[str]]:
    section = README.split("\n## Skills and evidence\n")[1].split("\n## ")[0].split("\n### Not demonstrated")[0]
    rows = [[cell.strip() for cell in line.strip("|").split("|")] for line in section.splitlines() if line.startswith("| ")]
    return [row for row in rows if row[0] != "Skill"]


def test_every_skill_points_to_files_that_exist():
    rows = _skill_rows()
    assert len(rows) >= 25
    for skill, evidence, status in rows:
        assert status in STATUSES, skill
        links = _local_links(evidence)
        assert links, skill
        for link in links:
            assert (config.ROOT / link).is_file(), f"{skill}: {link}"


def test_every_readme_link_resolves():
    for link in _local_links(README):
        assert (config.ROOT / link).exists(), link


def test_screenshots_in_the_readme_are_the_committed_ones():
    shown = {link for link in _local_links(README) if link.startswith("docs/screenshots/")}
    kept = {f"docs/screenshots/{path.name}" for path in (config.ROOT / "docs" / "screenshots").glob("*.png")}
    assert kept and shown == kept


def test_licence_is_present():
    text = (config.ROOT / "LICENSE").read_text(encoding="utf-8")
    assert text.startswith("MIT License") and "Ritik Nehra" in text
