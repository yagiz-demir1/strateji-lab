"""G-155: Nedensellik otomatik araştırma döngüsü (tur tur Gemini önerisi, günlük tur sınırı)."""

import json

import pandas as pd
import pytest

from test_causal_propose import CHAIN, ENERJI, _panel, _symbols
from vela.causal import forward, loop, sectors, trials


def _answer(*chains):
    return "```json\n" + json.dumps(list(chains), ensure_ascii=False) + "\n```"


SECOND = dict(CHAIN, mechanism="Kur yükselince bankalar düşer",
              steps=[{"column": "close:USDTRY=X", "direction": "up", "lag": [1, 1]},
                     {"column": sectors.column("BIST/Banka"), "direction": "down", "lag": [1, 3]}])


class Answers:
    def __init__(self, *texts):
        self.texts, self.prompts = list(texts), []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        return self.texts.pop(0)


@pytest.fixture
def logs(tmp_path):
    return (trials.Register(tmp_path / "denemeler.jsonl"), forward.ForwardLog(tmp_path / "ileri.jsonl"),
            loop.Budget(tmp_path / "dongu.json", limit=2))


def test_second_round_sees_first_round_discovery_only(logs):
    register, flog, budget = logs
    ask = Answers(_answer(CHAIN), _answer(SECOND))
    panel = _panel(link=0.9)
    first = loop.run_round(panel, "petrol", ask, register, flog, budget, symbols=_symbols())
    second = loop.run_round(panel, "petrol", ask, register, flog, budget, symbols=_symbols())
    assert first["round"] == 1 and second["round"] == 2
    p_disc = register.all()[0]["p_discovery"]
    assert f"{p_disc:.4g}" in ask.prompts[1]  # model önceki turun bulma sonucunu görür
    record = register.all()[0]
    assert f"{record['p_confirmation']:.4g}" not in ask.prompts[1]
    assert record["verdict"] not in ask.prompts[1]  # hüküm (doğrulama) gösterilmez
    assert [r["source"] for r in register.all()] == ["gemini", "gemini"] and len(flog.all()) == 2
    assert second["budget"] == {"used": 2, "limit": 2, "left": 0}


def test_daily_limit_stops_without_calling_the_model_and_resets_next_day(logs, tmp_path):
    register, flog, budget = logs
    ask = Answers(_answer(CHAIN), _answer(SECOND), _answer(CHAIN))
    day = pd.Timestamp("2026-12-10 10:00", tz="UTC")
    for _ in range(2):
        loop.run_round(_panel(n=1500), "x", ask, register, flog, budget, symbols=_symbols(), now=day)
    with pytest.raises(loop.LimitReached, match="2"):
        loop.run_round(_panel(n=1500), "x", ask, register, flog, budget, symbols=_symbols(), now=day)
    assert len(ask.prompts) == 2  # sınır doluyken model çağrılmaz
    assert budget.left(day + pd.Timedelta(days=1)) == 2  # ertesi gün sıfırlanır
    assert loop.Budget(tmp_path / "dongu.json", limit=2).used(day) == 2  # sayaç dosyada kalır


def test_failed_round_is_not_counted(logs):
    register, flog, budget = logs

    def broken(prompt):
        raise RuntimeError("kota doldu")

    with pytest.raises(RuntimeError):
        loop.run_round(_panel(n=1500), "x", broken, register, flog, budget, symbols=_symbols())
    assert budget.used() == 0 and register.all() == []


def test_limit_from_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("VELA_DONGU_LIMIT", "4")
    assert loop.Budget(tmp_path / "d.json").limit == 4
    monkeypatch.delenv("VELA_DONGU_LIMIT")
    assert loop.Budget(tmp_path / "d.json").limit == loop.DEFAULT_LIMIT == 10


def test_stocks_only_when_asked(logs):
    register, flog, budget = logs
    budget.limit = 5
    ask = Answers(_answer(CHAIN), _answer(SECOND))
    loop.run_round(_panel(n=1500), "x", ask, register, flog, budget, symbols=_symbols())
    assert "close:B1.IS" not in ask.prompts[0] and ENERJI in ask.prompts[0]
    loop.run_round(_panel(n=1500), "x", ask, register, flog, budget, symbols=_symbols(), allow_stocks=True)
    assert "close:B1.IS" in ask.prompts[1]
