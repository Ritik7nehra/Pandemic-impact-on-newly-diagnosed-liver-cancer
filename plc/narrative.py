"""Optional AI-assisted wording of validated aggregate results.

Calculations stay in `plc.metrics`. The model is sent metric names, definitions and the
direction of each change. It is not sent a count, a percentage or a record. It returns
one sentence per result with `{pre}` and `{pandemic}` placeholders, and code inserts
the values, the intervals and the metric IDs. A draft that breaks any rule in `verify`
is discarded and the fixed template is used instead.

    python -m plc.narrative                                # fixed template, no model, offline
    python -m plc.narrative --llm                          # Claude words a synthetic-data demo
    python -m plc.narrative --llm --allow-real-aggregates  # Claude words the study results

The rules stop invented numbers and unknown citations by construction. They only reduce,
and cannot remove, the risk of misleading wording, so a person still has to read the draft.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from plc import config, metrics, privacy, synthetic, transform
from plc.metrics import BY_ID, CHANGE, HCC, ICC, get
from plc.report import fmt, p_text

# https://platform.claude.com/docs/en/build-with-claude/structured-outputs
# https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback/server-side-fallback
MODEL = "claude-opus-5-6"
FALLBACK_BETA = "server-side-fallback-2026-07-01"
PRE, PAN = config.PRE, config.PAN

# One entry per reported result. The text is also the fallback when a draft is rejected.
TEMPLATES: dict[tuple[str, str], str] = {
    ("M01", HCC): "HCC referrals were {pre} before the pandemic and {pandemic} during it.",
    ("M01", ICC): "ICC referrals were {pre} before the pandemic and {pandemic} during it.",
    ("M02", HCC): "Symptomatic presentation among HCC referrals was {pre} before the pandemic and {pandemic} during it.",
    ("M03", HCC): "The share of HCC found by surveillance was {pre} before the pandemic and {pandemic} during it.",
    ("M04", HCC): "The share of HCC found incidentally was {pre} before the pandemic and {pandemic} during it.",
    ("M07", HCC): "Mean HCC tumour size was {pre} before the pandemic and {pandemic} during it.",
    ("M06", HCC): "Median HCC tumour size was {pre} before the pandemic and {pandemic} during it.",
    ("M08", ICC): "The share of ICC at stage IV was {pre} before the pandemic and {pandemic} during it.",
    ("M14", HCC): "Median wait from MDT discussion to first HCC treatment was {pre} before the pandemic and {pandemic} during it.",
    ("M17", HCC): "Survival at 9 months for HCC was {pre} before the pandemic and {pandemic} during it.",
    ("M17", ICC): "Survival at 9 months for ICC was {pre} before the pandemic and {pandemic} during it.",
}

CAVEATS = (
    "This compares two years at one centre. It cannot show that the pandemic caused any difference.",
    "Intervals are not adjusted for the number of comparisons made.",
)

SCHEMA = {
    "type": "object",
    "properties": {
        "sentences": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "metric_id": {"type": "string"},
                    "population": {"type": "string", "enum": [HCC, ICC]},
                    "text": {"type": "string"},
                },
                "required": ["metric_id", "population", "text"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["sentences"],
    "additionalProperties": False,
}

SYSTEM = """You word results for healthcare service managers. The results compare liver cancer referrals \
(HCC and ICC) in the year before the COVID-19 pandemic with the first pandemic year.

You receive a list of facts. Write exactly one plain English sentence for each fact, about that fact only.

Every sentence:
- names its population, HCC or ICC, and not the other one;
- contains {pre} and later {pandemic}, written exactly like that, once each. Software replaces them with \
the pre-pandemic and pandemic-year values, including units, so write no unit after them;
- has no numbers or quantity words of your own, no square brackets and no citations. The one exception is \
the horizon in a survival metric's name;
- agrees with pandemic_vs_pre. Use a word such as higher or lower only in the direction given. When \
interval_includes_no_change is true, word it cautiously;
- reports what was observed. It does not explain why, attribute cause, judge the change as good or bad, \
call it significant, or recommend an action. A reader will decide those things."""

UP_WORDS = frozenset("rose rise rises risen rising increase increased increases increasing higher more longer larger bigger grew grow growth up climbed gain gained".split())
DOWN_WORDS = frozenset("fell fall falls fallen falling decrease decreased decreases decreasing lower fewer less shorter smaller declined "
    "decline drop dropped drops reduced reduction down".split())
QUANTITY_WORDS = frozenset(
    "zero one two three four five six seven eight nine ten eleven twelve twenty thirty forty fifty hundred thousand dozen "
    "half halved third thirds quarter quarters double doubled doubles twice triple tripled majority minority most nearly almost".split()
)
BANNED_WORDS = frozenset(
    # cause and explanation
    "cause caused causes causing because due led leading resulted resulting result impact impacted effect effects affected "
    "attributable attributed driven drove owing thanks prompted consequence therefore thus reflects reflecting explains explained "
    "delay delayed "
    # judgement, strength of evidence and advice
    "significant significantly improved improvement improving worse worsened better dramatic dramatically sharp sharply "
    "substantial substantially marked markedly alarming proves proved demonstrates should must recommend recommended need needs".split()
)
HORIZONS = {"M17": r"\b(?:9|nine)[- ]months?\b"}


class DraftRejected(Exception):
    """The model's answer cannot be used. The message says why."""


@dataclass(frozen=True)
class Narrative:
    markdown: str
    source: str  # "template" or "model"
    problems: tuple[str, ...] = ()


def _usable(table: pd.DataFrame, metric_id: str, population: str) -> bool:
    rows = [get(table, metric_id, population, cohort) for cohort in (PRE, PAN, CHANGE)]
    return not any(row["suppressed"] or math.isnan(row["value"]) for row in rows)


def _null_value(metric_id: str) -> int:
    return 1 if metric_id == "M01" else 0  # M01's change is a rate ratio; the rest are differences


def _includes_no_change(row: pd.Series, metric_id: str) -> bool:
    if math.isnan(row["ci_low"]):
        return True
    return bool(row["ci_low"] <= _null_value(metric_id) <= row["ci_high"])


def facts(table: pd.DataFrame) -> list[dict]:
    """Everything the model is told about the results. Suppressed results are left out."""
    out = []
    for metric_id, population in TEMPLATES:
        if not _usable(table, metric_id, population):
            continue
        metric = BY_ID[metric_id]
        before = get(table, metric_id, population, PRE)["value"]
        after = get(table, metric_id, population, PAN)["value"]
        if fmt(before, metric.unit) == fmt(after, metric.unit):
            direction = "unchanged"
        else:
            direction = "higher" if after > before else "lower"
        out.append(
            {
                "metric_id": metric_id,
                "population": population,
                "metric": metric.name,
                "definition": metric.definition,
                "pandemic_vs_pre": direction,
                "interval_includes_no_change": _includes_no_change(get(table, metric_id, population, CHANGE), metric_id),
            }
        )
    return out


def check_sentence(text: str, fact: dict) -> list[str]:
    """Rules for one sentence against the one fact it cites."""
    problems = []
    if re.findall(r"\{[^{}]*\}", text) != ["{pre}", "{pandemic}"]:
        problems.append("needs {pre} then {pandemic}, once each")
    if len(text) > 300 or "\n" in text:
        problems.append("is too long")
    if re.search(r"\}\s*(%|mm\b|months?\b|percent\b|per cent\b|points?\b)", text):
        problems.append("repeats a unit after a placeholder")

    body = text.replace("{pre}", " ").replace("{pandemic}", " ")
    if fact["metric_id"] in HORIZONS:
        body = re.sub(HORIZONS[fact["metric_id"]], " ", body, flags=re.IGNORECASE)
    if any(char.isnumeric() for char in body) or "%" in body:
        problems.append("contains a number of its own")
    if any(char in body for char in "{}[]<>`*#|_") or "http" in body.lower():
        problems.append("contains markup, a link or a citation")
    if re.search(r"[.!?]\s+\S", body):
        problems.append("is more than one sentence")

    words = set(re.findall(r"[a-z]+(?:[-'][a-z]+)*", body.lower()))
    parts = {part for word in words for part in re.split(r"[-']", word)}
    if hits := sorted(parts & QUANTITY_WORDS):
        problems.append(f"uses quantity words: {', '.join(hits)}")
    if hits := sorted(parts & BANNED_WORDS):
        problems.append(f"uses causal, judging or advisory words: {', '.join(hits)}")
    # Whole words only, so that "follow-up" is not read as "up".
    if words & UP_WORDS and fact["pandemic_vs_pre"] != "higher":
        problems.append("says higher, but the value is not higher")
    if words & DOWN_WORDS and fact["pandemic_vs_pre"] != "lower":
        problems.append("says lower, but the value is not lower")

    other = ICC if fact["population"] == HCC else HCC
    if fact["population"] not in text or other in text:
        problems.append(f"must name {fact['population']} and only that population")
    return problems


def verify(sentences: list[dict], supplied: list[dict]) -> list[str]:
    """Every supplied fact gets exactly one sentence, so none can be quietly dropped."""
    wanted = {(f["metric_id"], f["population"]): f for f in supplied}
    seen: set[tuple[str, str]] = set()
    problems = []
    for sentence in sentences:
        key = (sentence["metric_id"], sentence["population"])
        label = f"{key[0]} {key[1]}"
        if key not in wanted:
            problems.append(f"{label}: cites a result that was not supplied")
        elif key in seen:
            problems.append(f"{label}: cited twice")
        else:
            problems += [f"{label}: {problem}" for problem in check_sentence(sentence["text"], wanted[key])]
        seen.add(key)
    problems += [f"{m} {p}: missing" for m, p in wanted if (m, p) not in seen]
    return problems


def _evidence(table: pd.DataFrame, metric_id: str, population: str) -> tuple[str, str]:
    """The uncertainty statement and citation for one result, written by code."""
    row = get(table, metric_id, population, CHANGE)
    unit = BY_ID[metric_id].unit
    if metric_id == "M01":
        digits, text = 2, f"Rate ratio {row['value']:.2f}"
    else:
        digits, text = 1, f"Difference {row['value']:+.1f} {'points' if unit == '%' else unit}"
    if not math.isnan(row["ci_low"]):
        verb = "includes" if _includes_no_change(row, metric_id) else "excludes"
        text += f", 95% CI {row['ci_low']:.{digits}f} to {row['ci_high']:.{digits}f}; the interval {verb} {_null_value(metric_id)} (no change)"
    if metric_id in ("M06", "M07", "M14") and not math.isnan(row["p_value"]):
        text += f"; {p_text(row['p_value'])}"
    cited = metric_id
    if metric_id == "M17":
        hazard = get(table, "M21", population, CHANGE)
        if not (hazard["suppressed"] or math.isnan(hazard["value"])):
            text += f". Adjusted hazard ratio over all follow-up {hazard['value']:.2f}, 95% CI {hazard['ci_low']:.2f} to {hazard['ci_high']:.2f}"
            cited = "M17, M21"
    return text + ".", f"[{cited}, {population}]"


def _document(table: pd.DataFrame, sentences: dict[tuple[str, str], str], label: str, synthetic_data: bool) -> str:
    lines = [f"> {label}"]
    if synthetic_data:
        lines.append("> **Synthetic data.** The records are fabricated and say nothing about patients.")
    lines.append("")
    for key in TEMPLATES:
        metric_id, population = key
        if not _usable(table, metric_id, population):
            lines.append(f"- {BY_ID[metric_id].name}, {population}: not shown (small counts or not estimable). [{metric_id}, {population}]")
            continue
        unit = BY_ID[metric_id].unit
        sentence = sentences[key]
        for placeholder, cohort in (("{pre}", PRE), ("{pandemic}", PAN)):
            sentence = sentence.replace(placeholder, fmt(get(table, metric_id, population, cohort)["value"], unit))
        note, citation = _evidence(table, metric_id, population)
        lines.append(f"- {sentence} {note} {citation}")
    lines += ["", *CAVEATS]
    return "\n".join(lines) + "\n"


def template(table: pd.DataFrame, synthetic_data: bool = False) -> Narrative:
    """Fixed wording. No model is involved."""
    label = "Fixed template filled in by code. No AI model was used."
    return Narrative(_document(table, TEMPLATES, label, synthetic_data), "template")


def request_sentences(client, supplied: list[dict], model: str = MODEL) -> tuple[list[dict], str]:
    """Ask the model for wording. Returns the sentences and the model that answered."""
    import anthropic

    try:
        response = client.beta.messages.create(
            model=model,
            max_tokens=16000,
            betas=[FALLBACK_BETA],
            fallbacks="default",
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
            system=SYSTEM,
            messages=[{"role": "user", "content": json.dumps({"facts": supplied})}],
        )
    except anthropic.AuthenticationError as exc:
        raise DraftRejected("the API rejected the credentials") from exc
    except anthropic.RateLimitError as exc:
        raise DraftRejected("the API rate limit was reached") from exc
    except anthropic.APIStatusError as exc:
        # The body names what was wrong with the request, such as the account having no credit.
        error = exc.body.get("error") if isinstance(exc.body, dict) else None
        reason = error.get("message") if isinstance(error, dict) else None
        raise DraftRejected(f"the API returned status {exc.status_code}" + (f": {reason}" if reason else "")) from exc
    except anthropic.APIConnectionError as exc:
        raise DraftRejected("the API could not be reached") from exc
    except (anthropic.AnthropicError, TypeError) as exc:  # TypeError: the SDK found no credentials
        raise DraftRejected(f"the request could not be sent: {exc}") from exc

    if response.stop_reason != "end_turn":  # refusal, max_tokens, schema failure and so on
        raise DraftRejected(f"the model stopped with {response.stop_reason}")
    try:
        sentences = json.loads([block.text for block in response.content if block.type == "text"][-1])["sentences"]
        if not all(isinstance(s[key], str) for s in sentences for key in ("metric_id", "population", "text")):
            raise TypeError("fields must be text")
    except (IndexError, KeyError, TypeError, ValueError) as exc:
        raise DraftRejected("the response was not the requested JSON") from exc
    return sentences, response.model


def draft(table: pd.DataFrame, client, model: str = MODEL, synthetic_data: bool = False) -> Narrative:
    """A verified model-worded narrative, or the template with the reasons the draft was dropped.

    `table` must already have been through `privacy.suppress_metrics`.
    """
    supplied = facts(table)
    try:
        sentences, served_by = request_sentences(client, supplied, model)
        problems = verify(sentences, supplied)
    except DraftRejected as exc:
        problems = [str(exc)]
    if problems:
        return Narrative(template(table, synthetic_data).markdown, "template", tuple(problems))
    wording = {(s["metric_id"], s["population"]): s["text"].strip() for s in sentences}
    label = f"**AI-generated draft. Needs human review.** Wording by {served_by}; code inserted every value, interval and metric ID."
    return Narrative(_document(table, wording, label, synthetic_data), "model")


def _client():
    try:
        import anthropic
    except ImportError as exc:
        raise SystemExit("The AI option needs the Anthropic SDK: pip install -r requirements-ai.txt") from exc
    return anthropic.Anthropic()


def safe_table(raw: pd.DataFrame) -> pd.DataFrame:
    return privacy.suppress_metrics(metrics.compute(transform.prepare_dataframe(raw)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--llm", action="store_true", help="ask Claude for the wording (sends a request to the Anthropic API)")
    parser.add_argument("--allow-real-aggregates", action="store_true", help="with --llm, describe the study or --input data instead of synthetic data")
    parser.add_argument("--input", type=Path, help="source-layout CSV (default: the study file)")
    parser.add_argument("--output", type=Path, help="write the Markdown here instead of printing it")
    args = parser.parse_args(argv)

    if args.llm and args.input and not args.allow_real_aggregates:
        parser.error("--llm uses synthetic data unless --allow-real-aggregates is given")
    use_synthetic = args.llm and not args.allow_real_aggregates
    raw = synthetic.generate() if use_synthetic else transform.read_csv_with_fallback(args.input or config.RAW_PATH)
    table = safe_table(raw)
    result = draft(table, _client(), synthetic_data=use_synthetic) if args.llm else template(table)

    for problem in result.problems:
        print(f"AI draft not used: {problem}", file=sys.stderr)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result.markdown, encoding="utf-8")
        print(f"Written to {args.output}")
    else:
        print(result.markdown, end="")
    return 1 if result.problems else 0


if __name__ == "__main__":
    sys.exit(main())
