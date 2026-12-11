"""G-169: nedensellik YZ karnesi (kaynağa göre geçme, doğrulama ve ileri test)."""

import pytest

from vela.causal import scorecard, trials


@pytest.fixture
def register(tmp_path):
    return trials.Register(tmp_path / "denemeler.jsonl")


def _add(register, source, p, verdict="desteklenmiyor"):
    register.add({"source": source, "label": source, "spec": {}, "p_discovery": p, "n_discovery": 100,
                  "verdict": verdict})


def test_empty_register_gives_zero_counts(register):
    card = scorecard.scorecard(register, [])
    assert {row["source"] for row in card["rows"]} == {"gemini", "arama", "hipotez"}
    for row in card["rows"]:
        assert row["trials"] == 0 and row["passed"] == 0 and row["supported"] == 0 and row["pass_rate"] is None
    assert card["comparison"]["p_value"] is None and "en az 20" in card["comparison"]["text"]


def test_counts_per_source_include_screened_candidates_and_forward(register):
    _add(register, "gemini", 1e-9, "destekleniyor")
    _add(register, "gemini", 0.6)
    register.add({"source": "arama", "label": "tarama", "cause": {}, "screened_p": [1e-9, 0.5, None, 0.7]})
    _add(register, "hipotez", 0.3)
    _add(register, None, 0.4)
    forward_rows = [{"source": "gemini", "status": "tutuyor"}, {"source": "gemini", "status": "bekliyor"},
                    {"source": "gemini", "status": "bekliyor"}, {"source": "hipotez", "status": "tutmuyor"}]
    rows = {row["source"]: row for row in scorecard.scorecard(register, forward_rows)["rows"]}
    gemini, search, own = rows["gemini"], rows["arama"], rows["hipotez"]
    assert gemini["trials"] == 2 and gemini["passed"] == 1 and gemini["pass_rate"] == 0.5
    assert gemini["supported"] == 1
    assert gemini["forward"] == {"tutuyor": 1, "tutmuyor": 0, "bekliyor": 2, "hata": 0}
    assert search["trials"] == 3 and search["unmeasured"] == 1 and search["passed"] == 1
    assert own["trials"] == 1 and own["forward"]["tutmuyor"] == 1
    assert rows["diger"]["trials"] == 1


def test_supported_uses_todays_family(register):
    _add(register, "gemini", 0.02, "destekleniyor")  # tek başına geçer, büyük ailede geçemez
    for _ in range(40):
        _add(register, "hipotez", 0.9)
    gemini = next(r for r in scorecard.scorecard(register, [])["rows"] if r["source"] == "gemini")
    assert gemini["passed"] == 0 and gemini["supported"] == 0


def test_comparison_needs_twenty_measured_trials_per_source(register):
    for _ in range(19):
        _add(register, "gemini", 1e-9)
    register.add({"source": "arama", "label": "t", "cause": {}, "screened_p": [0.9] * 30})
    card = scorecard.scorecard(register, [])
    assert card["comparison"]["p_value"] is None and "Gemini 19" in card["comparison"]["text"]


def test_comparison_detects_gemini_better_and_not_better(register):
    for _ in range(20):
        _add(register, "gemini", 1e-9)
    register.add({"source": "arama", "label": "t", "cause": {}, "screened_p": [0.9] * 40})
    better = scorecard.scorecard(register, [])["comparison"]
    assert better["p_value"] < 0.05 and "daha sık" in better["text"]


def test_comparison_not_better_when_rates_equal(tmp_path):
    register = trials.Register(tmp_path / "d.jsonl")
    for _ in range(20):
        _add(register, "gemini", 0.9)
    register.add({"source": "arama", "label": "t", "cause": {}, "screened_p": [0.9] * 30})
    result = scorecard.scorecard(register, [])["comparison"]
    assert result["p_value"] >= 0.05 and "şanstan ayrılmıyor" in result["text"]
