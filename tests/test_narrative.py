"""The narrative feature, tested with stand-in models. No test calls the real API."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import anthropic
import pytest

from plc import narrative, privacy


@pytest.fixture(scope="module")
def safe(table):
    return privacy.suppress_metrics(table)


@pytest.fixture(scope="module")
def supplied(safe):
    return narrative.facts(safe)


def good_sentences(supplied):
    return [
        {"metric_id": f["metric_id"], "population": f["population"], "text": narrative.TEMPLATES[(f["metric_id"], f["population"])]}
        for f in supplied
    ]


class FakeClient:
    def __init__(self, sentences, stop_reason="end_turn", text=None):
        self.requests = []
        body = text if text is not None else json.dumps({"sentences": sentences})
        response = SimpleNamespace(stop_reason=stop_reason, model="stand-in-model", content=[SimpleNamespace(type="text", text=body)])

        def create(**kwargs):
            self.requests.append(kwargs)
            return response

        self.beta = SimpleNamespace(messages=SimpleNamespace(create=create))


def test_template_cites_a_metric_on_every_result(safe):
    result = narrative.template(safe)
    bullets = [line for line in result.markdown.splitlines() if line.startswith("- ")]
    assert len(bullets) == len(narrative.TEMPLATES)
    assert all(line.endswith((", HCC]", ", ICC]")) and "[M" in line for line in bullets)
    assert "No AI model was used" in result.markdown
    assert "AI-generated" not in result.markdown


def test_fixed_templates_pass_the_same_rules_as_a_model(supplied):
    assert narrative.verify(good_sentences(supplied), supplied) == []


def test_accepted_draft_is_labelled_and_numbers_come_from_the_table(safe, supplied):
    result = narrative.draft(safe, FakeClient(good_sentences(supplied)))
    assert result.source == "model" and result.problems == ()
    assert "AI-generated draft. Needs human review." in result.markdown
    # Same sentences as the template, so everything after the label must match it exactly.
    assert result.markdown.split("\n", 1)[1] == narrative.template(safe).markdown.split("\n", 1)[1]


@pytest.mark.parametrize(
    ("addition", "reason"),
    [
        (" That is about 40 fewer people.", "number of its own"),
        (" roughly double", "quantity words"),
        (" because of the lockdown", "causal"),
        (" a significant change", "judging"),
        (" see [M99]", "markup, a link or a citation"),
        (" at http://example.test", "markup, a link or a citation"),
    ],
)
def test_bad_wording_is_rejected(safe, supplied, addition, reason):
    sentences = good_sentences(supplied)
    sentences[0]["text"] = sentences[0]["text"].rstrip(".") + addition
    result = narrative.draft(safe, FakeClient(sentences))
    assert result.source == "template"
    assert any(reason in problem for problem in result.problems), result.problems
    assert "AI-generated" not in result.markdown


@pytest.mark.parametrize(
    ("direction", "text", "ok"),
    [
        ("lower", "HCC referrals fell from {pre} to {pandemic}.", True),
        ("higher", "HCC referrals fell from {pre} to {pandemic}.", False),
        ("lower", "HCC referrals rose from {pre} to {pandemic}.", False),
        ("unchanged", "HCC referrals were higher, {pre} then {pandemic}.", False),
        ("lower", "HCC follow-up figures were {pre} and then {pandemic}.", True),
        ("lower", "HCC referrals fell from {pandemic} to {pre}.", False),
        ("lower", "HCC referrals fell from 190 to {pandemic}.", False),
        ("lower", "ICC referrals fell from {pre} to {pandemic}.", False),
        ("lower", "HCC referrals fell from {pre}% to {pandemic}.", False),
    ],
)
def test_sentence_rules(direction, text, ok):
    fact = {"metric_id": "M01", "population": "HCC", "pandemic_vs_pre": direction}
    assert (narrative.check_sentence(text, fact) == []) is ok


def test_the_survival_horizon_is_the_only_number_allowed():
    fact = {"metric_id": "M17", "population": "ICC", "pandemic_vs_pre": "lower"}
    assert narrative.check_sentence("ICC 9-month survival went from {pre} to {pandemic}.", fact) == []
    assert narrative.check_sentence("ICC 6-month survival went from {pre} to {pandemic}.", fact)


def test_a_model_cannot_drop_or_invent_a_result(supplied):
    sentences = good_sentences(supplied)
    assert any("missing" in p for p in narrative.verify(sentences[1:], supplied))
    assert any("twice" in p for p in narrative.verify(sentences + sentences[:1], supplied))
    invented = sentences + [{"metric_id": "M99", "population": "HCC", "text": "HCC was {pre} then {pandemic}."}]
    assert any("not supplied" in p for p in narrative.verify(invented, supplied))


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens", "schema_enforcement_failed"])
def test_incomplete_responses_fall_back(safe, supplied, stop_reason):
    result = narrative.draft(safe, FakeClient(good_sentences(supplied), stop_reason=stop_reason))
    assert result.source == "template"
    assert stop_reason in result.problems[0]


@pytest.mark.parametrize("text", ["not json", "{}", '{"sentences": [{"metric_id": "M01"}]}', '{"sentences": 3}'])
def test_malformed_responses_fall_back(safe, text):
    result = narrative.draft(safe, FakeClient([], text=text))
    assert result.source == "template" and "requested JSON" in result.problems[0]


def test_suppressed_results_are_not_sent_or_shown(safe):
    table = safe.copy()
    hidden = (table["metric_id"] == "M08") & (table["population"] == "ICC")
    table.loc[hidden, ["value", "ci_low", "ci_high", "numerator"]] = float("nan")
    table.loc[hidden, "suppressed"] = True
    assert ("M08", "ICC") not in {(f["metric_id"], f["population"]) for f in narrative.facts(table)}
    assert "Advanced stage, ICC: not shown" in narrative.template(table).markdown


def test_facts_carry_no_values(supplied):
    allowed = {"metric_id", "population", "metric", "definition", "pandemic_vs_pre", "interval_includes_no_change"}
    assert supplied
    for fact in supplied:
        assert set(fact) == allowed
        assert not any(isinstance(v, (int, float)) and not isinstance(v, bool) for v in fact.values())


def test_request_through_the_real_sdk_against_a_local_server(safe, supplied):
    """Checks what actually goes over the wire, using a loopback server in place of the API."""
    received = {}
    reply = {
        "id": "msg_local", "type": "message", "role": "assistant", "model": "claude-opus-5-6",
        "content": [{"type": "text", "text": json.dumps({"sentences": good_sentences(supplied)})}],
        "stop_reason": "end_turn", "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1},
    }

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            received["headers"] = dict(self.headers)
            received["body"] = json.loads(self.rfile.read(int(self.headers["content-length"])))
            data = json.dumps(reply).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        client = anthropic.Anthropic(api_key="local-test-only", base_url=f"http://127.0.0.1:{server.server_port}", max_retries=0)
        result = narrative.draft(safe, client)
    finally:
        server.shutdown()
        server.server_close()

    assert result.source == "model", result.problems
    body = received["body"]
    assert body["model"] == narrative.MODEL
    assert body["fallbacks"] == "default"
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert narrative.FALLBACK_BETA in received["headers"]["anthropic-beta"]
    assert json.loads(body["messages"][0]["content"]) == {"facts": supplied}


def test_a_rejected_request_reports_the_reason(safe):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["content-length"]))
            error = {"type": "invalid_request_error", "message": "Your credit balance is too low."}
            body = json.dumps({"type": "error", "error": error}).encode()
            self.send_response(400)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        client = anthropic.Anthropic(api_key="local-test-only", base_url=f"http://127.0.0.1:{server.server_port}", max_retries=0)
        result = narrative.draft(safe, client)
    finally:
        server.shutdown()
        server.server_close()

    assert result.source == "template"
    assert result.problems == ("the API returned status 400: Your credit balance is too low.",)


def test_command_line_uses_synthetic_data_unless_told_otherwise(monkeypatch, capsys, supplied):
    with pytest.raises(SystemExit):
        narrative.main(["--llm", "--input", "covid-liver.csv"])

    seen = {}

    def fake_draft(table, client, synthetic_data):
        seen["synthetic"] = synthetic_data
        return narrative.template(table, synthetic_data)

    monkeypatch.setattr(narrative, "draft", fake_draft)
    monkeypatch.setattr(narrative, "_client", lambda: None)
    capsys.readouterr()
    assert narrative.main(["--llm"]) == 0
    assert seen["synthetic"] is True and "Synthetic data" in capsys.readouterr().out
