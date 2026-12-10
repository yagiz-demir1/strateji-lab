"""G-153: Türkçe soruyu tek bir nedensellik zincirine çevirme (Gemini çevirir, motor ölçmez; kullanıcı test eder)."""

import json

import numpy as np
import pandas as pd
import pytest

from vela.causal import question, sectors, trials


def _symbols():
    rows = [("THYAO.IS", "BIST", "Ulaştırma", "hisse", "Türk Hava Yolları"),
            ("PGSUS.IS", "BIST", "Ulaştırma", "hisse", "Pegasus"),
            ("ASELS.IS", "BIST", "Savunma", "hisse", "Aselsan"),
            ("A", "NYSE", "Sağlık", "hisse", "Agilent"),
            ("XU100.IS", "BIST", "", "endeks", "BIST 100"), ("BZ=F", "NYMEX", "", "emtia", "Brent petrol"),
            ("USDTRY=X", "", "", "doviz", "USD/TRY")]
    return pd.DataFrame(rows, columns=["symbol", "exchange", "sector", "asset_class", "name"])


def _panel(n=1500):
    rng = np.random.default_rng(1)
    days = pd.bdate_range("2010-01-01", periods=n)
    data = {f"close:{s}": 100 * np.cumprod(1 + rng.normal(0, 0.01, n)) for s in _symbols()["symbol"]}
    return sectors.add_sector_series(pd.DataFrame(data, index=days), _symbols())


CHAIN = {"mechanism": "Petrol düşünce yakıt maliyeti düşer, havayolu kârı artar",
         "cause": {"column": "close:BZ=F", "direction": "down"},
         "steps": [{"column": "close:USDTRY=X", "direction": "down", "lag": [1, 1]},
                   {"column": "close:THYAO.IS", "direction": "up", "lag": [1, 3], "market": "close:XU100.IS"}]}


def _answer(*chains):
    return "Zincir:\n```json\n" + json.dumps(list(chains), ensure_ascii=False) + "\n```"


class FakeAsk:
    def __init__(self, text):
        self.text, self.prompts = text, []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        return self.text


def test_mentioned_stocks_by_code_or_full_name():
    symbols = _symbols()
    assert question.mentioned_stocks("Petrol düşerse THYAO ne olur?", symbols) == {"close:THYAO.IS"}
    assert question.mentioned_stocks("pegasus ve ASELS", symbols) == {"close:PGSUS.IS", "close:ASELS.IS"}
    # tek harfli kod hiç sayılmaz; "a" ya da cümle başındaki "A" hisse değildir
    assert question.mentioned_stocks("petrol a sektörü", symbols) == set()
    assert question.mentioned_stocks("A sektörü petrolden etkilenir mi?", symbols) == set()
    assert question.mentioned_stocks("Brent düşerse BIST 100?", symbols) == set()


def test_ordinary_words_are_not_tickers_and_turkish_letters_match_names():
    symbols = pd.concat([_symbols(), pd.DataFrame([("BIZIM.IS", "BIST", "Perakende", "hisse", "Bizim Toptan")],
                                                  columns=_symbols().columns)], ignore_index=True)
    assert question.mentioned_stocks("Faiz artarsa bizim bankalar ne olur?", symbols) == set()
    assert question.mentioned_stocks("Faiz artarsa BIZIM ne olur?", symbols) == {"close:BIZIM.IS"}
    assert question.mentioned_stocks("TÜRK HAVA YOLLARI petrolden etkilenir mi?", symbols) == {"close:THYAO.IS"}
    assert question.mentioned_stocks("turk hava yollari?", symbols) == {"close:THYAO.IS"}


def test_prompt_lists_only_the_mentioned_stock():
    ask = FakeAsk(_answer(CHAIN))
    question.translate(_panel(), "Petrol düşerse THYAO ne olur?", ask, symbols=_symbols())
    prompt = ask.prompts[0]
    assert "close:THYAO.IS" in prompt and "Petrol düşerse THYAO ne olur?" in prompt
    assert "close:PGSUS.IS" not in prompt and "close:ASELS.IS" not in prompt
    assert "tek bir zincir" in prompt.lower()


def test_translate_returns_first_valid_chain_and_records_nothing(tmp_path):
    register = trials.Register(tmp_path / "denemeler.jsonl")
    bad = {**CHAIN, "steps": [{"column": "close:PGSUS.IS", "direction": "up", "lag": [1, 1]},
                              {"column": "close:USDTRY=X", "direction": "down", "lag": [1, 1]}]}
    ask = FakeAsk(_answer(bad, CHAIN))
    result = question.translate(_panel(), "Petrol düşerse THYAO ne olur?", ask, symbols=_symbols())
    assert result["spec"]["steps"][1]["column"] == "close:THYAO.IS"
    assert result["spec"]["steps"][1]["market"] == "close:XU100.IS"
    assert result["mechanism"].startswith("Petrol düşünce")
    assert result["stocks"] == ["close:THYAO.IS"]
    assert any("PGSUS" in item["reason"] for item in result["rejected"])
    assert register.all() == []  # çeviri deneme değildir; kullanıcı "Test et"e basınca deneme olur


def test_translate_without_valid_chain_explains_why():
    with pytest.raises(ValueError, match="kullanılabilir sütunlarda yok"):
        question.translate(_panel(), "Petrol düşerse Pegasus?", FakeAsk(_answer(
            {**CHAIN, "cause": {"column": "close:YOK", "direction": "down"}})), symbols=_symbols())
    with pytest.raises(ValueError, match="JSON"):
        question.translate(_panel(), "Petrol?", FakeAsk("Bilmiyorum."), symbols=_symbols())
