"""Command line entry point.

    python -m claims_sim            # print the simulated measure report
    python -m claims_sim --write    # write the report and the test case document
    python -m claims_sim --check    # fail if either committed document is out of date
"""
from __future__ import annotations

import argparse

from claims_sim import BANNER
from claims_sim.generate import generate
from claims_sim.measure import BENEFICIARIES, HERE, SEED, report, run
from claims_sim.scenarios import uat_document


def documents() -> dict:
    return {
        HERE / "report.md": report(run(generate(BENEFICIARIES, SEED))),
        HERE / "docs" / "uat_test_cases.md": uat_document(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m claims_sim", description="Simulated claim journey and quality measure.")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--write", action="store_true")
    action.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    if not (args.write or args.check):
        print(report(run(generate(BENEFICIARIES, SEED))))
        return 0
    stale = []
    for path, text in documents().items():
        if args.write:
            path.parent.mkdir(exist_ok=True)
            path.write_text(text, encoding="utf-8")
        elif not path.exists() or path.read_text(encoding="utf-8") != text:
            stale.append(path.relative_to(HERE).as_posix())
    if stale:
        print(f"Out of date: {', '.join(stale)}. Run `python -m claims_sim --write`.")
        return 1
    print(f"{BANNER}. " + ("Documents written." if args.write else "Documents are up to date."))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
