"""G-118: reel getiri (enflasyondan arındırılmış sonuç). Ağa çıkılmaz; makro klasörü testte geçicidir."""

import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from stratlab.web.app import create_app
from stratlab.web.real_returns import real_summary

BASE = "http://127.0.0.1:8000"
OWN = {"Origin": BASE}
ALWAYS = '@strateji(ad="Hep içeride")\ndef h(f, g, p):\n    return f.close > 0, f.close < 0\n'
INDEX = pd.bdate_range("2020-01-01", "2023-12-29", name="date")
CATALOG = "name,title,unit,frequency,source\ntufe_tr,Türkiye TÜFE,endeks,aylik,OECD\ncpi_us,ABD TÜFE,endeks,aylik,BLS\n"


def write_series(name: str, first: str, last: str, monthly: float) -> None:
    """Aylık endeks: her ay `monthly` kadar artar; dönemden 45 gün sonra yayımlanır."""
    folder = Path(os.environ["STRATLAB_MAKRO_DIR"])
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "seriler.csv").write_text(CATALOG, encoding="utf-8")
    periods = pd.date_range(first, last, freq="MS")
    lines = ["period,value,published"] + [
        f"{p.date()},{100 * (1 + monthly) ** i!r},{(p + pd.Timedelta(days=45)).date()}" for i, p in enumerate(periods)]
    (folder / f"{name}.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def equity(total: float) -> pd.Series:
    return pd.Series(np.linspace(1.0, 1.0 + total, len(INDEX)), index=INDEX)


def test_real_return_removes_inflation_known_at_each_day():
    write_series("tufe_tr", "2019-06-01", "2024-01-01", 0.02)
    summary, note = real_summary(equity(1.0), equity(0.5), "TRY")
    assert note is None and summary["series"] == "tufe_tr" and summary["title"] == "Türkiye TÜFE"
    # 01.01.2020'de bilinen son dönem Kasım 2019 (16 Aralık'ta yayımlandı): 5. ay; 29.12.2023'te Kasım 2023: 53. ay.
    inflation = 1.02 ** (53 - 5) - 1
    assert summary["inflation"] == pytest.approx(inflation)
    assert summary["total_return"] == pytest.approx(2.0 / (1 + inflation) - 1)
    assert summary["benchmark_total_return"] == pytest.approx(1.5 / (1 + inflation) - 1)
    assert summary["total_return"] < 1.0 and summary["last_period"] == "2024-01-01"


@pytest.mark.parametrize("first, last, currency, expected", [
    ("2019-06-01", "2024-01-01", "JPY", "JPY için enflasyon serisi tanımlı değil"),
    ("2020-06-01", "2024-01-01", "TRY", "test daha erken başlıyor"),
    ("2019-06-01", "2023-03-01", "TRY", "2023-03-01 döneminde bitiyor"),  # seri testin sonunu kapsamıyor
    ("2019-06-01", "2024-01-01", "USD", "henüz indirilmedi"),             # cpi_us dosyası yok
])
def test_real_return_is_skipped_with_a_reason(first, last, currency, expected):
    write_series("tufe_tr", first, last, 0.02)
    summary, note = real_summary(equity(1.0), equity(0.5), currency)
    assert summary is None and expected in note


def source(ticker, start, end):
    rng = np.random.default_rng(sum(map(ord, ticker)))
    close = 100 * np.exp(np.cumsum(rng.normal(0.0005, 0.012, len(INDEX))))
    if ticker == "USDTRY=X":
        close = np.linspace(6.0, 29.0, len(INDEX))
    return pd.DataFrame({"open": close, "high": close * 1.005, "low": close * 0.995, "close": close,
                         "volume": 1000.0}, index=INDEX)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("STRATLAB_HOLDOUT_START", "2030-01-01")
    return TestClient(create_app(source=source, store_root=tmp_path / "depo", results_db=tmp_path / "s.sqlite"),
                      base_url=BASE)


def run(client, symbol="GARAN.IS", **assumptions):
    body = {"symbol": symbol, "timeframe": "1d", "code": ALWAYS, "cost_bps": 0, "period": "gelistirme"}
    if assumptions:
        body["assumptions"] = assumptions
    response = client.post("/api/strategy/test", json=body, headers=OWN)
    assert response.status_code == 200, response.text
    return response.json()


def test_api_reports_real_return_in_the_measurement_currency(client):
    write_series("tufe_tr", "2019-06-01", "2024-01-01", 0.02)
    write_series("cpi_us", "2019-06-01", "2024-01-01", 0.003)
    local = run(client)
    assert local["real"]["series"] == "tufe_tr"
    nominal, inflation = local["metrics"]["total_return"], local["real"]["inflation"]
    assert local["real"]["total_return"] == pytest.approx((1 + nominal) / (1 + inflation) - 1)
    assert local["real"]["total_return"] < nominal
    assert local["real"]["benchmark_total_return"] == pytest.approx(local["real"]["total_return"])  # hep içeride = al-tut

    usd = run(client, currency="USD")  # USD ölçümünde ABD enflasyonu
    assert usd["real"]["series"] == "cpi_us"
    assert usd["real"]["inflation"] == pytest.approx(1.003 ** (53 - 5) - 1)
    assert run(client, symbol="AAPL")["real"]["series"] == "cpi_us"  # USD varlık
    write_series("cpi_de", "2019-06-01", "2024-01-01", 0.002)
    assert run(client, symbol="SAP.DE")["real"]["series"] == "cpi_de"  # EUR varlık: Almanya TÜFE'si


def test_api_without_macro_data_still_works(client):
    body = run(client)
    assert body["real"] is None
    assert any("Reel getiri hesaplanmadı" in note for note in body["notes"])
