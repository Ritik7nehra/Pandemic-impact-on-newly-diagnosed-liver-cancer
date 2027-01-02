"""The README's charts and generated tables come from the data, and every file it shows exists."""
import re

import pytest

from plc import config, showcase

README = showcase.README.read_text(encoding="utf-8")


def test_committed_charts_and_tables_match_the_data():
    stale = [path.name for path, text in showcase.build().items() if path.read_text(encoding="utf-8") != text]
    assert stale == [], "run python -m plc.showcase"


def test_every_image_the_readme_shows_exists():
    shown = re.findall(r'(?:src|srcset)="([^"]+)"', README)
    assert len(shown) >= 9
    for link in shown:
        assert (config.ROOT / link).is_file(), link


def test_every_contents_link_has_a_heading():
    headings = {re.sub(r"[^a-z0-9 -]", "", title.lower()).replace(" ", "-") for title in re.findall(r"(?m)^#{2,3} (.+)$", README)}
    assert set(re.findall(r"\]\(#([^)]+)\)", README)) <= headings


def test_every_chart_offers_phones_a_narrow_version_first():
    pictures = re.findall(r"<picture>(.*?)</picture>", README, re.S)
    assert pictures
    for picture in pictures:
        media, link = re.findall(r'<source media="([^"]+)" srcset="([^"]+)">', picture)[0]
        # GitHub rewrites any rule naming a colour scheme and loses the width with it, so the phone rule must name width only.
        assert media == "(max-width: 600px)" and link.endswith("-phone.svg")


@pytest.mark.parametrize("name", ["referrals-light.svg", "referrals-phone.svg"])
def test_no_bar_in_a_chart_is_labelled_with_a_small_count(name):
    chart = (showcase.ASSETS / name).read_text(encoding="utf-8")
    labels = [int(text) for text in re.findall(r'text-anchor="middle">(\d+)<', chart)]
    assert labels and all(value == 0 or value >= config.SMALL_CELL for value in labels)
