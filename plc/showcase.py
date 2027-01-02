"""Charts and result tables for the README, drawn from the suppressed figures the static page shows.

    python -m plc.showcase          # rewrite docs/assets/*.svg and the generated parts of README.md
    python -m plc.showcase --check  # fail if they are out of date

Nothing here reads a record except through `page.payload`, so the README states no figure the page does not.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

from plc import config, page, report, transform

ALL, HCC, ICC = config.POPULATIONS
README = config.ROOT / "README.md"
ASSETS = config.ROOT / "docs" / "assets"
PERIODS = (("pre", "Before (Mar 2019 to Feb 2020)"), ("post", "During (Mar 2020 to Feb 2021)"))
THEMES = {
    "light": {"bg": "#ffffff", "ink": "#0f172a", "muted": "#4b5768", "line": "#e2e8f0", "pre": "#1f6fd1", "post": "#c8500f"},
    "dark": {"bg": "#101c2f", "ink": "#f8fafc", "muted": "#a7b0c0", "line": "#263650", "pre": "#338ced", "post": "#e76624"},
}
HEADLINES = (
    ("Hepatocellular carcinoma (HCC) referrals", "M01", HCC),
    ("HCC presenting with symptoms", "M02", HCC),
    ("HCC mean tumour size", "M07", HCC),
    ("HCC median tumour size", "M06", HCC),
    ("Intrahepatic cholangiocarcinoma (ICC) at stage IV", "M08", ICC),
    ("HCC alive at 9 months", "M17", HCC),
    ("ICC alive at 9 months", "M17", ICC),
)
CARDS = (("Liver cancer referrals", "M01", ALL), ("HCC with symptoms", "M02", HCC), ("ICC at stage IV", "M08", ICC), ("ICC alive at 9 months", "M17", ICC))


def _metric(data: dict, metric_id: str, population: str) -> dict:
    return next(r for r in data["metrics"] if r["id"] == metric_id and r["population"] == population)


def _value(cell: dict | None, unit: str) -> str:
    return "hidden" if cell is None else report.fmt(cell["value"], unit)


def change_text(row: dict) -> str:
    cell, kind, unit = row["change"], row["compares"], row["unit"]
    if row["hidden"]:
        return "hidden (small counts)"
    if cell is None:
        return report.p_text(float("nan") if row["p"] is None else row["p"]) or "not estimable"
    digits = 2 if kind in ("rate ratio", "hazard ratio", "association") else 1
    text = {
        "rate ratio": f"rate ratio {cell['value']:.2f}",
        "hazard ratio": f"hazard ratio {cell['value']:.2f}",
        "association": f"Cramer's V {cell['value']:.2f}",
        "difference (points)": f"{cell['value']:+.1f} points",
    }.get(kind, f"{cell['value']:+.1f} {unit}")
    if cell["low"] is None:
        return text
    return f"{text} ({cell['low']:.{digits}f} to {cell['high']:.{digits}f})"


def _before_after(row: dict) -> tuple[str, str]:
    if row["compares"] in ("association", "test only", "hazard ratio"):
        return "-", "-"
    return _value(row["pre"], row["unit"]), _value(row["post"], row["unit"])


def findings_table(data: dict) -> str:
    lines = ["| Finding | Before → during | Difference (95% CI) | Metric |", "|---------|-----------------|---------------------|--------|"]
    for label, metric_id, population in HEADLINES:
        row = _metric(data, metric_id, population)
        before, after = _before_after(row)
        lines.append(f"| {label} | {before} → {after} | {change_text(row)} | {metric_id} |")
    return "\n".join(lines)


def metrics_table(data: dict) -> str:
    lines = ["| ID | Measure | Group | Before | During | Change (95% CI) |", "|----|---------|-------|--------|--------|-----------------|"]
    for row in data["metrics"]:
        before, after = _before_after(row)
        lines.append(f"| {row['id']} | {row['name']} | {row['population']} | {before} | {after} | {change_text(row)} |")
    return "\n".join(lines)


def _svg(width: int, height: int, theme: dict, label: str, body: list[str]) -> str:
    head = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{label}" font-family="-apple-system, Segoe UI, Helvetica, Arial, sans-serif">'
    )
    card = f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" fill="{theme["bg"]}" stroke="{theme["line"]}"/>'
    return "\n".join([head, card, *body, "</svg>"]) + "\n"


def _text(x: float, y: float, content: str, fill: str, size: int = 13, anchor: str = "start", bold: bool = False) -> str:
    weight = ' font-weight="700"' if bold else ""
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}"{weight}>{content}</text>'


def _legend(theme: dict, y: float, narrow: bool) -> list[str]:
    out = []
    for position, (key, name) in enumerate(PERIODS):
        x, line = (16, y + position * 20) if narrow else (24 + position * 230, y)
        out.append(f'<rect x="{x}" y="{line - 10}" width="11" height="11" rx="3" fill="{theme[key]}"/>')
        out.append(_text(x + 18, line, name, theme["muted"], 13 if narrow else 12))
    return out


def _heading(theme: dict, lines: tuple[str, ...], narrow: bool) -> list[str]:
    """The title, on one line when there is room and on two when not, then the legend under it."""
    if narrow:
        return [*(_text(16, 28 + i * 20, line, theme["ink"], 16, bold=True) for i, line in enumerate(lines)), *_legend(theme, 74, True)]
    return [_text(24, 32, " ".join(lines), theme["ink"], 16, bold=True), *_legend(theme, 58, False)]


def cards(data: dict, theme: dict, narrow: bool = False) -> str:
    body = []
    for position, (title, metric_id, population) in enumerate(CARDS):
        row = _metric(data, metric_id, population)
        x, y = (20 + position % 2 * 170, position // 2 * 118) if narrow else (20 + position * 190, 0)
        before, after = _before_after(row)
        if row["compares"] == "rate ratio":  # on a card, a percentage reads faster than a ratio
            change = f"{(row['post']['value'] / row['pre']['value'] - 1) * 100:+.0f}%"
        else:
            change = change_text(row).split(" (")[0]
        body += [
            _text(x, y + 34, title, theme["muted"], 12),
            _text(x, y + 70, after, theme["ink"], 30, bold=True),
            _text(x, y + 94, f"was {before}", theme["muted"], 12),
            _text(x, y + 116, change, theme["post"], 13, bold=True),
        ]
    return _svg(*((360, 252) if narrow else (780, 134)), theme, "Four headline figures, before and during the pandemic", body)


def bars(title: tuple[str, ...], groups: list[str], series: dict[str, list[float | None]], suffix: str, theme: dict, narrow: bool = False) -> str:
    width, left, base, tall, bar = (360, 16, 288, 160, 32) if narrow else (780, 24, 262, 160, 43)
    size = 13 if narrow else 12
    top = max(v for values in series.values() for v in values if v is not None)
    step = (width - 2 * left) / len(groups)
    body = _heading(theme, title, narrow)
    body.append(f'<line x1="{left}" y1="{base}" x2="{width - left}" y2="{base}" stroke="{theme["line"]}"/>')
    for index, group in enumerate(groups):
        centre = left + step * (index + 0.5)
        for offset, (key, _) in enumerate(PERIODS):
            value = series[key][index]
            x = centre - bar - 2 + offset * (bar + 4)
            if value is None:
                body.append(_text(x + bar / 2, base - 6, "hidden", theme["muted"], 11, "middle"))
                continue
            height = tall * value / top
            radius = min(4.0, height)
            body.append(
                f'<path d="M{x:.1f} {base}v{-(height - radius):.1f}q0 {-radius:.1f} {radius:.1f} {-radius:.1f}h{bar - 2 * radius:.1f}'
                f'q{radius:.1f} 0 {radius:.1f} {radius:.1f}v{height - radius:.1f}z" fill="{theme[key]}"/>'
            )
            body.append(_text(x + bar / 2, base - height - 6, f"{value:.0f}{suffix}", theme["ink"], size, "middle"))
        body.append(_text(centre, base + 20, group, theme["muted"], size, "middle"))
    return _svg(width, base + 34, theme, " ".join(title), body)


def survival_curves(data: dict, theme: dict, narrow: bool = False) -> str:
    months = 33
    body = _heading(theme, ("Survival after first MDT discussion", "(Kaplan-Meier)"), narrow)
    size = 12 if narrow else 11
    for panel, kind in enumerate((HCC, ICC)):
        # Side by side on a wide screen, one above the other on a phone.
        left, top, wide, tall = (52, 134 + panel * 216, 292, 140) if narrow else (62 + panel * 372, 104, 320, 170)
        body.append(_text(left, top - (10 if narrow else 16), kind, theme["ink"], 13, bold=True))
        for share in (0, 50, 100):
            y = top + tall * (1 - share / 100)
            body.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + wide}" y2="{y:.1f}" stroke="{theme["line"]}"/>')
            body.append(_text(left - 8, y + 4, f"{share}%", theme["muted"], size, "end"))
        for month in (0, 9, 18, 27):
            body.append(_text(left + wide * month / months, top + tall + 18, str(month), theme["muted"], size, "middle"))
        body.append(_text(left + wide / 2, top + tall + 36, "months", theme["muted"], size, "middle"))
        for key, _ in PERIODS:
            points = data["survival"][kind][key]
            path = ""
            for point in points:
                x, y = left + wide * point["month"] / months, top + tall * (1 - point["alive"] / 100)
                path += f"M{x:.1f} {y:.1f}" if not path else f"H{x:.1f}V{y:.1f}"
            body.append(f'<path d="{path}" fill="none" stroke="{theme[key]}" stroke-width="2"/>')
    return _svg(*((360, 536) if narrow else (780, 336)), theme, "Survival curves for HCC and ICC, before and during the pandemic", body)


def _follows_phone_theme(svg: str) -> str:
    """One file that switches itself to light. GitHub drops the width rule from an image source that also names a colour
    scheme, so the phone chart cannot be offered as a light and dark pair."""
    rules = "".join(f'[{use}="{THEMES["dark"][key]}"]{{{use}:{THEMES["light"][key]}}}' for key in THEMES["dark"] for use in ("fill", "stroke"))
    return svg.replace("\n", f"\n<style>@media (prefers-color-scheme: light) {{{rules}}}</style>\n", 1)


def images(data: dict) -> dict[str, str]:
    quarters = data["time"]["quarterly"][ALL]
    routes = data["breakdowns"][HCC]["presentation"]
    shares = {key: [cell["pct"] for cell in routes[key]["cells"]] for key, _ in PERIODS}

    def draw(theme: dict, narrow: bool = False) -> dict[str, str]:
        return {
            "headline": cards(data, theme, narrow),
            "referrals": bars(("New referrals per quarter,", "all primary liver cancer"), data["time"]["quarters"], quarters, "", theme, narrow),
            "presentation": bars(("How patients with HCC", "came to attention"), routes["categories"], shares, "%", theme, narrow),
            "survival": survival_curves(data, theme, narrow),
        }

    out = {f"{chart}-{name}.svg": svg for name, theme in THEMES.items() for chart, svg in draw(theme).items()}
    out |= {f"{chart}-phone.svg": _follows_phone_theme(svg) for chart, svg in draw(THEMES["dark"], narrow=True).items()}
    return out


def fill(readme: str, blocks: dict[str, str]) -> str:
    for name, content in blocks.items():
        pattern = re.compile(rf"(<!-- generated:{name} -->\n).*?(<!-- /generated:{name} -->)", re.S)
        readme, found = pattern.subn(lambda m, c=content: f"{m.group(1)}\n{c}\n\n{m.group(2)}", readme)
        if found != 1:
            raise SystemExit(f"README.md needs exactly one '{name}' block")
    return readme


def build() -> dict[Path, str]:
    """Every file this module writes, with its contents."""
    data = page.payload(transform.load_analysis_frame(config.RAW_PATH))
    out = {ASSETS / name: text for name, text in images(data).items()}
    out[README] = fill(README.read_text(encoding="utf-8"), {"findings": findings_table(data), "metrics": metrics_table(data)})
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="fail if the committed files are out of date")
    check = parser.parse_args().check
    stale = [path for path, text in build().items() if not path.is_file() or path.read_text(encoding="utf-8") != text]
    if check:
        if stale:
            raise SystemExit("Out of date: " + ", ".join(str(p.relative_to(config.ROOT)) for p in stale) + ". Run python -m plc.showcase")
        print("README results and charts are up to date")
        return
    ASSETS.mkdir(parents=True, exist_ok=True)
    for path, text in build().items():
        path.write_text(text, encoding="utf-8")
    print(f"Rewrote {len(stale)} file(s)")


if __name__ == "__main__":
    main()
