"""G-168: Gemini nedensellik önerisinde geri bildirim (redler, örnek yetersiz, konu özeti) ve zorunlu JSON."""

import io
import json
import urllib.error

import pytest

from vela.causal import forward, propose, question, trials
from vela.research.gemini import GeminiProposer
from tests.test_causal_propose import CHAIN, ENERJI, FakeAsk, _answer, _panel, _symbols


@pytest.fixture
def logs(tmp_path):
    return (trials.Register(tmp_path / "denemeler.jsonl"), forward.ForwardLog(tmp_path / "ileri.jsonl"),
            propose.RejectLog(tmp_path / propose.REJECT_FILE))


BAD = {"mechanism": "uydurma", "cause": {"column": "close:YOK", "direction": "down"},
       "steps": [{"column": "close:USDTRY=X", "direction": "down", "lag": [1, 1]},
                 {"column": ENERJI, "direction": "down", "lag": [1, 1]}]}


# --- redler -------------------------------------------------------------------------------------------------------

def test_rejections_are_logged_and_shown_in_next_prompt(logs):
    register, log, rejects = logs
    panel = _panel(n=1500)
    propose.propose(panel, "petrol", FakeAsk(_answer(BAD)), register, log, symbols=_symbols(), reject_log=rejects)
    saved = rejects.recent()
    assert len(saved) == 1 and "close:YOK" in saved[0]["reason"]
    ask = FakeAsk(_answer())
    propose.propose(panel, "petrol", ask, register, log, symbols=_symbols(), reject_log=rejects)
    assert "Reddedilen önceki öneriler" in ask.prompts[0] and "close:YOK kullanılabilir sütunlarda yok" in ask.prompts[0]


def test_reject_log_keeps_newest_ten(tmp_path):
    rejects = propose.RejectLog(tmp_path / propose.REJECT_FILE)
    rejects.add([{"chain": {"n": i}, "reason": f"neden {i}"} for i in range(15)])
    recent = rejects.recent()
    assert len(recent) == 10 and recent[-1]["reason"] == "neden 14" and recent[0]["reason"] == "neden 5"


def test_prompt_without_reject_log_still_works(logs):
    register, log, _ = logs
    ask = FakeAsk(_answer(BAD))
    result = propose.propose(_panel(n=1500), "petrol", ask, register, log, symbols=_symbols())
    assert result["rejected"] and "Reddedilen önceki öneriler" not in ask.prompts[0]


# --- örnek yetersiz ve konu özeti -------------------------------------------------------------------------------

def test_small_sample_history_is_flagged():
    lines = propose._history_lines([{"label": "seyrek", "spec": CHAIN, "p_discovery": 0.5, "n_discovery": 12},
                                    {"label": "yeterli", "spec": CHAIN, "p_discovery": 0.5, "n_discovery": 140}])
    first, second = lines.splitlines()
    assert "örnek yetersiz" in first and "örnek yetersiz" not in second


def test_topics_summarize_all_sources_without_confirmation(logs):
    register, _, _ = logs
    for source in ("arama", "hipotez", "gemini"):
        register.add({"source": source, "label": source, "spec": CHAIN, "p_discovery": 0.2, "n_discovery": 90,
                      "p_confirmation": 0.987654, "verdict": "desteklenmiyor"})
    lines = propose.topics(register)
    assert "close:BZ=F ↓" in lines and ENERJI in lines and "3 deneme" in lines
    prompt = propose.build_prompt("x", propose.allowed_columns(_panel(n=600), _symbols()),
                                  propose.history(register), 2, topics=lines)
    assert "Denenmiş konular" in prompt and "0.987654" not in prompt and "desteklenmiyor" not in prompt


# --- şema --------------------------------------------------------------------------------------------------------

class SchemaAsk(FakeAsk):
    def __call__(self, prompt, schema=None):
        self.schema = schema
        return super().__call__(prompt)


def test_propose_and_question_pass_schema_to_capable_ask(logs):
    register, log, _ = logs
    ask = SchemaAsk(_answer(CHAIN))
    propose.propose(_panel(n=1500), "petrol", ask, register, log, symbols=_symbols())
    assert ask.schema == propose.CHAIN_SCHEMA
    ask = SchemaAsk(json.dumps([CHAIN], ensure_ascii=False))  # JSON modunda kod bloğu yok
    result = question.translate(_panel(n=1500), "Petrol düşerse enerji?", ask, symbols=_symbols())
    assert ask.schema == propose.CHAIN_SCHEMA and result["spec"]["cause"]["column"] == "close:BZ=F"


def _reply(text):
    return {"candidates": [{"content": {"parts": [{"text": text}]}}]}


class Http:
    def __init__(self, responses):
        self.responses, self.bodies = list(responses), []

    def __call__(self, request, timeout=None):
        self.bodies.append(json.loads(request.data.decode("utf-8")))
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return io.BytesIO(json.dumps(item).encode("utf-8"))


def _proposer(http):
    return GeminiProposer({"free": "k"}, models=["m1"], opener=http, sleep=lambda s: None)


def test_gemini_json_mode_only_with_schema_and_no_temperature():
    http = Http([_reply("[]"), _reply("düz")])
    gemini = _proposer(http)
    assert gemini.ask("a", schema=propose.CHAIN_SCHEMA) == "[]"
    assert gemini.ask("b") == "düz"
    with_schema, plain = (body["generationConfig"] for body in http.bodies)
    assert with_schema["responseMimeType"] == "application/json"
    assert with_schema["responseJsonSchema"] == propose.CHAIN_SCHEMA
    assert "responseMimeType" not in plain and "responseJsonSchema" not in plain
    assert "temperature" not in with_schema and "temperature" not in plain


def test_gemini_falls_back_to_plain_when_json_mode_rejected():
    refused = urllib.error.HTTPError("u", 400, "Bad Request", {},
                                     io.BytesIO(b'{"error": {"message": "Invalid JSON payload: responseJsonSchema"}}'))
    http = Http([refused, _reply("```json\n[]\n```"), _reply("[]")])
    gemini = _proposer(http)
    assert gemini.ask("a", schema=propose.CHAIN_SCHEMA) == "```json\n[]\n```"
    gemini.ask("b", schema=propose.CHAIN_SCHEMA)
    assert "responseMimeType" in http.bodies[0]["generationConfig"]
    assert all("responseMimeType" not in body["generationConfig"] for body in http.bodies[1:])


def test_schema_accepts_example_chain():
    schema = propose.CHAIN_SCHEMA
    assert schema["type"] == "array"
    item = schema["items"]
    assert set(item["required"]) == {"mechanism", "cause", "steps"}
    assert set(CHAIN) <= set(item["properties"])
    assert item["properties"]["steps"]["items"]["properties"]["direction"]["enum"] == ["up", "down"]


def test_other_bad_request_is_not_retried_without_json():
    from vela.research.gemini import ModelError
    bad_key = urllib.error.HTTPError("u", 400, "Bad Request", {},
                                     io.BytesIO(b'{"error": {"message": "API key not valid", "status": "INVALID_ARGUMENT"}}'))
    http = Http([bad_key])
    with pytest.raises(ModelError):
        _proposer(http).ask("a", schema=propose.CHAIN_SCHEMA)
    assert len(http.bodies) == 1


def test_not_measured_but_valid_chains_are_not_logged_as_mistakes(tmp_path):
    rejects = propose.RejectLog(tmp_path / propose.REJECT_FILE)
    rejects.add([{"chain": {}, "reason": "bu zincir zaten denendi (yeni deneme sayılmaz)"},
                 {"chain": {}, "reason": "istenenden fazla öneri (2); ölçülmedi"},
                 {"chain": {}, "reason": "neden: close:A1.IS bir hisse; otomatik öneride sadece sektör düzeyi"},
                 {"chain": {}, "reason": "mekanizma yok"}])
    assert [r["reason"] for r in rejects.recent()] == ["mekanizma yok"]


def test_json_mode_prompt_asks_for_bare_json(logs):
    register, log, _ = logs
    ask = SchemaAsk(_answer(CHAIN))
    propose.propose(_panel(n=1500), "petrol", ask, register, log, symbols=_symbols())
    assert propose.JSON_WORDS in ask.prompts[0] and propose.BLOCK_WORDS not in ask.prompts[0]
