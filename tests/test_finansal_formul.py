"""Finansal oranlar formülde, strateji kodunda, grafikte ve tarayıcıda (G-285). Ağa çıkılmaz."""

from datetime import date

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

import vela.indicators.builtin  # noqa: F401  (gösterge kaydını doldurur)
from vela.data import fundamentals_pit as pit
from vela.data.store import resample_prices, write_prices
from vela.indicators import formula, registry
from vela.indicators.timeframe import higher_prices
from vela.scan.screener import scan
from vela.strategies.python_strategy import compile_strategy, lookahead_dates
from vela.web.app import create_app

BASE = "http://127.0.0.1:8000"
OWN = {"Origin": BASE}
INDEX = pd.bdate_range("2022-01-03", "2025-12-31", name="date")
FK_CODE = ('@strateji(ad="Ucuz")\ndef u(f, g, p):\n'
           '    return g.fk() < 12, g.fk() > 14\n')
MA_CODE = '@strateji(ad="Ortalama")\ndef o(f, g, p):\n    return f.close > g.sma(5), f.close < g.sma(5)\n'


def prices_frame(ticker="GARAN.IS"):
    close = pd.Series(10.0, index=INDEX)
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1000.0,
                         "raw_close": close})


def quarter_tables():
    """2022–2024 çeyrekleri: 2023'ten itibaren net kâr artıyor (F/K düşüyor)."""
    ends = pd.date_range("2022-03-31", "2024-12-31", freq="QE")
    net = [10.0] * 4 + [15.0] * 4 + [25.0] * 4
    income = pd.DataFrame([[100.0] * 12, net], index=["Total Revenue", "Net Income"], columns=ends)
    balance = pd.DataFrame([[1000.0] * 12, [100.0] * 12], index=["Stockholders Equity", "Ordinary Shares Number"],
                           columns=ends)
    return {"income_quarterly": income, "balance_quarterly": balance, "source": "Sahte"}


def with_ratios(frame, symbol="GARAN.IS"):
    records = pit.records_from_tables(symbol, quarter_tables())
    out = frame.copy()
    ratios = pit.on_bars(records, out)
    for column in pit.COLUMNS:
        out[column] = ratios[column].to_numpy()
    return out


# ---------- Kayıt ve formül ----------

def test_nine_ratios_are_registered_without_params():
    for name in pit.RATIOS:
        defn = registry.get(name)
        assert defn.param_specs == {} and defn.outputs == [name] and defn.display == "panel" and defn.title


def test_formula_uses_ratio_and_missing_data_never_matches():
    frame = with_ratios(prices_frame())
    signal = formula.evaluate("fk() < 12", frame)
    assert signal.dtype == bool
    first = frame["fin_fk"].first_valid_index()
    assert not signal.loc[:first].iloc[:-1].any()  # veri yokken koşul sağlanmaz
    assert signal.iloc[-1]  # 2024 kârı: 1000 / 100 = 10
    bare = formula.evaluate("fk() < 12", prices_frame())  # sütun yok (hisse değil / veri yok)
    assert not bare.any()


def test_strategy_code_uses_ratios_and_passes_lookahead_check():
    frame = with_ratios(prices_frame())
    strategy = compile_strategy(FK_CODE)
    positions = strategy.positions(frame)
    assert positions.iloc[-1] == 1 and positions.iloc[0] == 0
    assert lookahead_dates(strategy, frame) == []


def test_weekly_and_monthly_keep_last_value():
    frame = with_ratios(prices_frame())
    weekly = resample_prices(frame, "1w")
    assert "fin_fk" in weekly.columns
    assert weekly["fin_fk"].iloc[-1] == frame["fin_fk"].iloc[-1]
    assert "fin_fk" in higher_prices(frame, "1w").columns
    code = '@strateji(ad="H")\ndef h(f, g, p):\n    return g.haftalik.fk() < 12, g.haftalik.fk() > 14\n'
    assert compile_strategy(code).positions(frame).iloc[-1] == 1
    monthly = resample_prices(frame, "1mo")
    assert monthly["fin_fk"].iloc[-1] == frame["fin_fk"].iloc[-1]
    assert higher_prices(frame, "1mo")["fin_fk"].dropna().iloc[-1] == pytest.approx(10.0)
    code = '@strateji(ad="A")\ndef a(f, g, p):\n    return g.aylik.fk() < 12, g.aylik.fk() > 14\n'
    assert compile_strategy(code).positions(frame).iloc[-1] == 1


def test_period_last_value_keeps_empty_day():
    """Oran haftanın son günü boşaldıysa (ör. zarar açıklandı) haftalık değer de boş; eski değer taşınmaz."""
    frame = with_ratios(prices_frame())
    frame.loc[frame.index[-1], "fin_fk"] = np.nan
    assert np.isnan(resample_prices(frame, "1w")["fin_fk"].iloc[-1])


def test_want_detects_names_only_as_words():
    import contextvars  # bayrak bu testin kendi bağlamında kalsın (sonraki testlere sızmasın)

    def check():
        return pit.want("fk() < 10"), pit.want("return g.pddd() < 1, f.close > 0"), pit.wanted()

    assert contextvars.Context().run(check) == (True, True, True)


def test_run_with_keeps_flag_inside():
    import contextvars

    def check():
        inside = pit.run_with(True, pit.wanted)
        return inside, pit.wanted()

    assert contextvars.Context().run(check) == (True, False)


def test_want_ignores_other_names():
    import contextvars

    def check():
        return pit.want("sma(close, 20) > close", "fkx = 1", None), pit.wanted()

    assert contextvars.Context().run(check) == (False, False)


# ---------- Tarayıcı ----------

def test_scan_prepare_adds_ratios(tmp_path):
    write_prices("GARAN.IS", prices_frame(), root=tmp_path)
    write_prices("AKBNK.IS", prices_frame(), root=tmp_path)
    table = scan(["GARAN.IS", "AKBNK.IS"], "fk() < 12", root=tmp_path,
                 prepare=lambda symbol, frame: with_ratios(frame) if symbol == "GARAN.IS" else frame)
    assert table["symbol"].tolist() == ["GARAN.IS"]


# ---------- Web ----------

@pytest.fixture
def make(tmp_path, monkeypatch):
    monkeypatch.setenv("VELA_HOLDOUT_START", "2030-01-01")  # bütün veri geliştirme dönemi
    calls = []

    def fundamentals_source(symbol, first):
        calls.append(symbol)
        return quarter_tables(), []

    def _make():
        app = create_app(source=lambda ticker, start, end: prices_frame(ticker), store_root=tmp_path / "depo",
                         results_db=tmp_path / "sonuc.sqlite", fundamentals_pit_source=fundamentals_source)
        return TestClient(app, base_url=BASE)

    return _make, calls


def strategy_test(client, code, symbol="GARAN.IS"):
    body = {"symbol": symbol, "timeframe": "1d", "code": code, "cost_bps": 10, "period": "gelistirme"}
    return client.post("/api/strategy/test", json=body, headers=OWN)


def test_strategy_with_ratio_downloads_and_warns(make):
    factory, calls = make
    client = factory()
    response = strategy_test(client, FK_CODE)
    assert response.status_code == 200, response.text
    body = response.json()
    assert calls == ["GARAN.IS"]
    assert "Finansal veri (Sahte):" in body["warning"] and "yasal son başvuru" in body["warning"]
    assert body["metrics"]["trades"] >= 1


def test_strategy_without_ratio_makes_no_request(make):
    factory, calls = make
    client = factory()
    response = strategy_test(client, MA_CODE)
    assert response.status_code == 200, response.text
    assert calls == [] and "Finansal veri" not in (response.json()["warning"] or "")


def test_non_stock_symbol_gets_clear_note(make):
    factory, calls = make
    client = factory()
    response = strategy_test(client, FK_CODE, symbol="XU100.IS")
    assert response.status_code == 200, response.text
    assert "bir hisse değil" in response.json()["warning"] and calls == []


def test_indicator_api_draws_ratio(make):
    factory, calls = make
    client = factory()
    body = client.get("/api/indicator", params={"symbol": "GARAN.IS", "name": "fk"}).json()
    values = [p["value"] for p in body["series"][0]["points"]]
    assert values and values[-1] == pytest.approx(10.0)
    assert calls == ["GARAN.IS"]
