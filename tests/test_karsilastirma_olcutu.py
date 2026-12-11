"""G-341 (Yağız 11.12): strateji testinde TL / EUR ölçümü ve karşılaştırma ölçütü (al-tut, endeks, mevduat faizi).

Ağa çıkılmaz: sahte fiyatlar `test_assumptions_api.frame`'den (USDTRY=X yükselir: TL değer kaybeder).
"""

import os
from pathlib import Path

import pytest

from test_assumptions_api import MA, OWN, expected, frame, make, run  # noqa: F401  (make: fikstür)
from vela.data.cash import cash_series
from vela.engine.backtest import run_buy_and_hold
from vela.web.benchmarks import market_index


def compare(client, benchmark, symbol="GARAN.IS", **assumptions):
    """Tek test, karşılaştırma ayrı alan (varsayımların dışında)."""
    body = {"symbol": symbol, "timeframe": "1d", "code": MA, "cost_bps": 10, "period": "gelistirme",
            "benchmark": benchmark, "assumptions": assumptions}
    return client.post("/api/strategy/test", json=body, headers=OWN)


def test_eur_measure_goes_through_usd(make):
    body = run(make(), currency="EUR").json()
    garan, usdtry, eurusd = frame("GARAN.IS")["close"], frame("USDTRY=X")["close"], frame("EURUSD=X")["close"]
    want = expected("GARAN.IS", MA, close=garan / usdtry / eurusd)
    assert body["metrics"]["total_return"] == pytest.approx(want["total_return"])
    assert any("EUR bazında" in note for note in body["notes"])


def test_try_measure_converts_a_dollar_stock_and_keeps_a_lira_stock(make):
    client = make()
    body = run(client, symbol="AAPL", currency="TRY").json()
    want = expected("AAPL", MA, close=frame("AAPL")["close"] * frame("USDTRY=X")["close"])
    assert body["metrics"]["total_return"] == pytest.approx(want["total_return"])
    assert body["metrics"]["total_return"] > run(client, symbol="AAPL").json()["metrics"]["total_return"]  # TL düştü
    same = run(client, currency="TRY").json()  # GARAN zaten TL
    assert same["metrics"] == run(client).json()["metrics"]


def test_default_benchmark_is_buy_and_hold(make):
    body = run(make()).json()
    assert body["benchmark_label"] == "Al-tut"
    assert "benchmark" not in body["assumptions"]  # varsayımlar (ve geçmiş kayıtları) değişmez


def test_index_benchmark_is_the_market_index_in_the_measure_currency(make):
    client = make()
    body = compare(client, "index").json()
    assert body["benchmark_label"] == "BIST 100 endeksi"
    index = frame("XU100.IS")["close"]

    def hold(close):  # al-tut ile aynı hesap (aynı maliyet)
        equity = run_buy_and_hold(close, cost_bps=10)["equity"]
        return equity.iloc[-1] / equity.iloc[0] - 1

    assert body["benchmark"]["total_return"] == pytest.approx(hold(index))
    assert body["metrics"] == run(client).json()["metrics"]  # strateji aynı; sadece karşılaştırma değişir
    usd = compare(client, "index", currency="USD").json()
    assert usd["benchmark"]["total_return"] == pytest.approx(hold(index / frame("USDTRY=X")["close"]))
    assert any("BIST 100" in note for note in body["notes"])


def test_index_benchmark_falls_back_for_the_index_itself_and_unknown_markets(make):
    client = make()
    body = compare(client, "index", symbol="XU100.IS").json()
    assert body["benchmark_label"] == "Al-tut" and any("endeksin kendisi" in n for n in body["notes"])
    assert market_index("GC=F") is None and market_index("AAPL") == "^GSPC" and market_index("SAP.DE") == "^GDAXI"


def test_cash_benchmark_compounds_the_policy_rate(make):
    (Path(os.environ["VELA_FAIZ_DIR"]) / "TRY.csv").write_text("date,annual_pct\n2010-01-01,20\n", encoding="utf-8")
    body = compare(make(), "cash").json()
    assert body["benchmark_label"] == "Mevduat (politika faizi)"
    days = frame("GARAN.IS").index
    rf = cash_series(days, "TRY", "TRY")["risk_free"]
    assert body["benchmark"]["total_return"] == pytest.approx((1 + rf).prod() / (1 + rf.iloc[0]) - 1, rel=1e-6)
    assert body["benchmark"]["total_return"] > 0


def test_unknown_benchmark_is_422(make):
    assert compare(make(), "altin").status_code == 422


def test_cash_benchmark_without_rate_data_stays_buy_and_hold(make):
    body = compare(make(), "cash").json()  # testlerde faiz klasörü boş
    assert body["benchmark_label"] == "Al-tut"
    assert any("faiz verisi bu dönemi kapsamıyor" in note for note in body["notes"])
