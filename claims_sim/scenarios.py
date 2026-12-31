"""Test patients, one for each path through the claim journey and the measure.

Each case builds its own records, so the outcome depends on nothing else. The same list drives the
automated tests and the generated test case document.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from claims_sim import BANNER, codes
from claims_sim.generate import Builder
from claims_sim.measure import Result, run

LABELS = {"met": "Met", "exception": "Exception", "not_met": "Not met", "not_reported": "Not reported", None: "Not in denominator"}
FLAGS = ("met_without_imaging_claim", "imaging_contradicts_code")
ON = "2026-05-04"  # a date inside the measurement period, after the default visit


@dataclass(frozen=True)
class Outcome:
    status: str | None
    rejects: tuple[str, ...] = ()
    flags: tuple[str, ...] = ()

    def describe(self) -> str:
        parts = [LABELS[self.status]]
        if self.flags:
            parts.append("flag: " + ", ".join(flag.replace("_", " ") for flag in self.flags))
        if self.rejects:
            parts.append("rejected: " + ", ".join(self.rejects))
        return "; ".join(parts)


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    build: Callable[[Builder], str]  # adds records and returns the beneficiary under test
    expected: Outcome


def outcome(result: Result, bene: str) -> Outcome:
    row = result.patients[result.patients["BENE_ID"] == bene]
    rejects = tuple(sorted(result.claims["REJECT_CD"].dropna()))
    if row.empty:
        return Outcome(None, rejects)
    record = row.iloc[0]
    return Outcome(record["status"], rejects, tuple(flag for flag in FLAGS if record[flag]))


def actual(scenario: Scenario) -> Outcome:
    builder = Builder()
    bene = scenario.build(builder)
    return outcome(run(builder.extract()), bene)


def _eligible_then(*steps: Callable[[Builder, str], None], **patient) -> Callable[[Builder], str]:
    """An eligible patient, followed by further records for them."""

    def build(builder: Builder) -> str:
        bene = builder.eligible(**patient)
        for step in steps:
            step(builder, bene)
        return bene

    return build


def _image(service: str = codes.ULTRASOUND, on: str = ON, **kwargs) -> Callable[[Builder, str], None]:
    return lambda builder, bene: builder.claim(bene, on, service, **{"dx": ("K7460",), **kwargs})


def _report(code: str, on: str = ON) -> Callable[[Builder, str], None]:
    return lambda builder, bene: builder.report(bene, on, code)


def _visit_only(*diagnoses: tuple[str, ...], on: str = "2026-03-02", service: str = codes.VISIT, **patient) -> Callable[[Builder], str]:
    def build(builder: Builder) -> str:
        bene = builder.patient(**patient)
        for dx in diagnoses:
            builder.claim(bene, on, service, dx=dx)
        return bene

    return build


def _eligible_on_two_visits(builder: Builder) -> str:
    bene = builder.patient()
    builder.claim(bene, "2026-03-02", dx=("B182",))
    builder.claim(bene, ON, dx=("K7460",))
    return bene


def _closed_provider(builder: Builder, bene: str) -> None:
    builder.provider("SIM-P900", end="2026-04-30")
    builder.claim(bene, ON, codes.ULTRASOUND, dx=("K7460",), provider="SIM-P900")


def _twice(builder: Builder, bene: str) -> None:
    for _ in range(2):
        builder.claim(bene, ON, codes.ULTRASOUND, dx=("K7460",))


def _unknown_beneficiary(builder: Builder, bene: str) -> None:
    builder.claim("SIM-UNKNOWN", ON, codes.ULTRASOUND, dx=("K7460",))


BOTH = ("B182", "K7460")

_CASES = (
    ("Ultrasound", _eligible_then(_image()), Outcome("met")),
    ("CT with contrast", _eligible_then(_image(codes.CT_CONTRAST)), Outcome("met")),
    ("MRI with contrast", _eligible_then(_image(codes.MRI_CONTRAST)), Outcome("met")),
    ("CT without contrast only", _eligible_then(_image(codes.CT_NO_CONTRAST)), Outcome("not_reported")),
    ("Reported as met (G9455), no imaging claim", _eligible_then(_report("G9455")), Outcome("met", flags=("met_without_imaging_claim",))),
    ("Medical or patient reason reported (G9456)", _eligible_then(_report("G9456")), Outcome("exception")),
    ("Reported as not done (G9457)", _eligible_then(_report("G9457")), Outcome("not_met")),
    ("No imaging and nothing reported", _eligible_then(), Outcome("not_reported")),
    ("Not done, then a reason: most favourable counts", _eligible_then(_report("G9457"), _report("G9456", "2026-08-03")), Outcome("exception")),
    ("Reported not done, but imaging claimed", _eligible_then(_report("G9457"), _image()), Outcome("met", flags=("imaging_contradicts_code",))),
    ("Hepatitis C without cirrhosis", _visit_only(("B182",)), Outcome(None)),
    ("Cirrhosis without hepatitis C", _visit_only(("K7460",)), Outcome(None)),
    ("Both diagnoses, on separate visits", _eligible_on_two_visits, Outcome("not_reported")),
    ("Both diagnoses, but no visit", _visit_only(BOTH, service=codes.ULTRASOUND), Outcome(None)),
    ("Aged 17 on the visit date", _visit_only(BOTH, birth="2008-03-03"), Outcome(None)),
    ("18th birthday on the visit date", _visit_only(BOTH, birth="2008-03-02"), Outcome("not_reported")),
    ("Visit the day before the measurement period", _visit_only(BOTH, on="2025-12-31"), Outcome(None)),
    ("Ultrasound the day before the measurement period", _eligible_then(_image(on="2025-12-31")), Outcome("not_reported")),
    ("Imaging billed after the provider's enrolment ended", _eligible_then(_closed_provider), Outcome("not_reported", ("PE01",))),
    ("Claim line with no diagnosis code", _eligible_then(_image(dx=())), Outcome("not_reported", ("CE01",))),
    ("Service end date before start date", _eligible_then(_image(thru="2026-05-03")), Outcome("not_reported", ("CE02",))),
    ("Diagnosis code written with a dot", _visit_only(("B18.2", "K7460")), Outcome(None, ("CE03",))),
    ("Negative allowed amount", _eligible_then(_image(amount=-5.0)), Outcome("not_reported", ("CE04",))),
    ("Claim for an unknown beneficiary", _eligible_then(_unknown_beneficiary), Outcome("not_reported", ("EH01",))),
    ("Medicare Advantage member", _visit_only(BOTH, ma="Y"), Outcome(None, ("EH02",))),
    ("Imaging after Part B cover ended", _eligible_then(_image(), partb_end="2026-04-30"), Outcome("not_reported", ("EH02",))),
    ("Imaging dated after death", _eligible_then(_image(), death="2026-04-30"), Outcome("not_reported", ("EH03",))),
    ("Same imaging claim submitted twice", _eligible_then(_twice), Outcome("met", ("EH04",))),
)
SCENARIOS = tuple(Scenario(f"UAT-{number:02d}", title, build, expected) for number, (title, build, expected) in enumerate(_CASES, start=1))


def uat_document() -> str:
    lines = [
        "# Test cases for user acceptance",
        "",
        f"**{BANNER}.**",
        "",
        "Generated by `python -m claims_sim --write`; each actual result comes from running the case. These are written as a user acceptance test plan. "
        "They run automatically, and no business user has reviewed or accepted them.",
        "",
        "| ID | Scenario | Expected | Actual | Result |",
        "|---|---|---|---|---|",
    ]
    for scenario in SCENARIOS:
        got = actual(scenario)
        verdict = "Pass" if got == scenario.expected else "**FAIL**"
        lines.append(f"| {scenario.id} | {scenario.title} | {scenario.expected.describe()} | {got.describe()} | {verdict} |")
    return "\n".join(lines) + "\n"
