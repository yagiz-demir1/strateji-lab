"""08.12 optimizasyon: temizlenmiş günlük veri bellekte tutulur.

Her istek sembolün Parquet dosyasını yeniden okuyup veri temizliğinden (`data.quality`) geçiriyordu: 100 sembollük
toplu testi tekrar çalıştırınca sürenin yarısı buydu. Dosya değişmedikçe (değişme zamanı ve boyut aynı) temizlik
yeniden yapılmaz; dosya yenilenince yapılır. Cevaplar aynı kalır.
"""

import os

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

import vela.web.app as web_app
from vela.web.app import create_app


def source(ticker, start, end):
    rng = np.random.default_rng(sum(map(ord, ticker)))
    index = pd.bdate_range("2020-01-01", pd.Timestamp.today().normalize(), name="date")
    close = 100 * np.exp(np.cumsum(rng.normal(0.0002, 0.01, len(index))))
    return pd.DataFrame({"open": close, "high": close * 1.01, "low": close * 0.99, "close": close,
                         "volume": 1000.0}, index=index)


@pytest.fixture
def cleaned(monkeypatch):
    """Veri temizliğinin kaç kez çalıştığını sayar."""
    calls = []
    real = web_app.clean_prices
    monkeypatch.setattr(web_app, "clean_prices", lambda df: calls.append(1) or real(df))
    return calls


def candles(client, symbol, timeframe="1d"):
    response = client.get("/api/candles", params={"symbol": symbol, "timeframe": timeframe})
    assert response.status_code == 200, response.text
    return response.json()


def test_unchanged_file_is_cleaned_once_and_answers_stay_the_same(tmp_path, cleaned):
    client = TestClient(create_app(source=source, store_root=tmp_path / "depo"))
    first = candles(client, "GARAN.IS")
    weekly = candles(client, "GARAN.IS", "1w")
    quotes = client.get("/api/quotes", params={"symbols": "GARAN.IS"}).json()
    assert len(cleaned) == 1  # üç istek, tek temizlik
    assert candles(client, "GARAN.IS") == first and candles(client, "GARAN.IS", "1w") == weekly
    assert quotes[0]["close"] == pytest.approx(first["candles"][-1]["close"])
    assert len(cleaned) == 1

    fresh = TestClient(create_app(source=source, store_root=tmp_path / "depo"))  # bellek boş: dosyadan
    assert candles(fresh, "GARAN.IS") == first and candles(fresh, "GARAN.IS", "1w") == weekly


def test_refreshed_file_is_cleaned_again(tmp_path, cleaned):
    store = tmp_path / "depo"
    client = TestClient(create_app(source=source, store_root=store))
    candles(client, "GARAN.IS")
    path = store / "1d" / "GARAN.IS.parquet"
    old = path.stat().st_mtime - 7 * 3600  # 6 saatten eski: sonraki istekte yeniden indirilir ve yazılır
    os.utime(path, (old, old))
    candles(client, "GARAN.IS")
    assert len(cleaned) == 2


def test_a_caller_cannot_change_the_remembered_data(tmp_path):
    client = TestClient(create_app(source=source, store_root=tmp_path / "depo"), base_url="http://127.0.0.1:8000")
    code = ('@strateji(ad="Ortalama üstü", parametreler={"n": 20})\n'
            'def o(f, g, p):\n    return f.close > g.sma(p.n), f.close < g.sma(p.n)\n')
    body = {"symbol": "GARAN.IS", "timeframe": "1d", "code": code, "period": "gelistirme"}
    before = candles(client, "GARAN.IS")
    first = client.post("/api/strategy/test", json=body, headers={"Origin": "http://127.0.0.1:8000"}).json()
    second = client.post("/api/strategy/test", json=body, headers={"Origin": "http://127.0.0.1:8000"}).json()
    assert first["metrics"] == second["metrics"] and first["equity"] == second["equity"]
    assert candles(client, "GARAN.IS") == before  # testler (saat dilimi, USD çevrimi) bellekteki veriyi bozmaz


def test_memory_keeps_at_most_the_limit(tmp_path, cleaned, monkeypatch):
    monkeypatch.setattr(web_app, "DAILY_MEMORY_MAX", 2)
    client = TestClient(create_app(source=source, store_root=tmp_path / "depo"))
    for symbol in ("GARAN.IS", "AKBNK.IS", "ISCTR.IS"):
        candles(client, symbol)
    assert len(cleaned) == 3
    candles(client, "ISCTR.IS")
    candles(client, "AKBNK.IS")
    assert len(cleaned) == 3  # son ikisi bellekte
    candles(client, "GARAN.IS")
    assert len(cleaned) == 4  # en eski kullanılan çıkarılmıştı
