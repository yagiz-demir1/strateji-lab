"""G-074, G-078, G-082, G-087, G-083, G-094: Web arka ucu API testleri.

Testler internete çıkmaz: sahte fiyat kaynakları ve geçici veri deposu kullanılır.
"""

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from stratlab.data.symbols import load_symbols
from stratlab.results.db import count_trials
from stratlab.web.app import create_app

IST = "Europe/Istanbul"
BASE_URL = "http://127.0.0.1:8000"
HEADERS = {"Origin": BASE_URL}


def fake_prices():
    index = pd.bdate_range("2024-01-01", periods=10, name="date")
    close = pd.Series([100.0 + i for i in range(10)], index=index)
    return pd.DataFrame(
        {
            "open": close - 0.5,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "volume": 1000.0,
        }
    )


def two_bist_days_hourly():
    idx = pd.DatetimeIndex(
        [pd.Timestamp(f"2026-11-0{day} {hour}:00", tz=IST) for day in (2, 3) for hour in range(10, 18)],
        name="date",
    )
    return pd.DataFrame(
        {
            "open": [100.0 + i for i in range(16)],
            "high": [100.5 + i for i in range(16)],
            "low": [99.5 + i for i in range(16)],
            "close": [100.25 + i for i in range(16)],
            "volume": [10.0 * (i + 1) for i in range(16)],
        },
        index=idx,
        dtype=float,
    )


class CountingSource:
    def __init__(self, data=None, error=None):
        self.calls = 0
        self.data = fake_prices() if data is None else data
        self.error = error

    def __call__(self, ticker, start, end):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.data


class HourlySource:
    def __init__(self, data=None, error=None):
        self.calls = 0
        self.data = two_bist_days_hourly() if data is None else data
        self.error = error

    def __call__(self, symbol):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.data


@pytest.fixture
def source():
    return CountingSource()


@pytest.fixture
def hourly_source():
    return HourlySource()


@pytest.fixture
def results_db(tmp_path):
    return tmp_path / "sonuclar.sqlite"


@pytest.fixture
def client(source, hourly_source, results_db, tmp_path):
    return TestClient(
        create_app(
            source=source,
            store_root=tmp_path / "depo",
            hourly_source=hourly_source,
            results_db=results_db,
        ),
        base_url=BASE_URL,
    )


def test_symbols_list_in_file_order_with_fields(client):
    data = client.get("/api/symbols").json()
    expected = load_symbols()
    assert [row["symbol"] for row in data] == expected["symbol"].tolist()
    thy = next(row for row in data if row["symbol"] == "THYAO.IS")
    assert thy["name"] == "Türk Hava Yolları"


def test_daily_candles_values_order_and_unix_time(client):
    data = client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1d"}).json()
    assert "candles" in data
    assert len(data["candles"]) == 10
    assert data["candles"][0]["time"] == 1704067200


def test_missing_symbol_is_downloaded_once_then_read_from_store(client, source):
    client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1d"})
    assert source.calls == 1
    client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1d"})
    assert source.calls == 1


def test_unknown_symbol_is_404(client):
    assert client.get("/api/candles", params={"symbol": "YOK", "timeframe": "1d"}).status_code == 404


def test_indicators_list_endpoint(client):
    data = client.get("/api/indicators").json()
    assert any(i["name"] == "rsi" for i in data)


def test_indicator_calculation_sma(client):
    data = client.get("/api/indicator", params={"symbol": "AAPL", "name": "sma", "window": 5}).json()
    assert len(data["series"][0]["points"]) == 6


def test_financials_annual(client):
    data = client.get("/api/financials", params={"symbol": "AAPL"}).json()
    assert data["available"] is True


def test_watchlists_lifecycle(client):
    res = client.put("/api/watchlists/KullaniciListesi", json={"symbols": ["AAPL", "THYAO.IS"]})
    assert res.status_code == 200
    lists = client.get("/api/watchlists").json()
    assert any(item["name"] == "KullaniciListesi" for item in lists)
    del_res = client.delete("/api/watchlists/KullaniciListesi")
    assert del_res.status_code == 200
    lists_after = client.get("/api/watchlists").json()
    assert not any(item["name"] == "KullaniciListesi" for item in lists_after)


MA_CODE = """
@strateji(ad="Test Stratejisi", parametreler={"pencere": 5})
def test_strat(f, g, p):
    ort = g.sma(p.pencere)
    return f.close > ort, f.close < ort
"""


def test_strategy_test_success(client, results_db):
    payload = {
        "code": MA_CODE,
        "symbol": "THYAO.IS",
        "params": {"pencere": 3},
        "cost_bps": 5.0,
    }
    response = client.post("/api/strategy/test", json=payload, headers=HEADERS)
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Test Stratejisi"
    assert data["params"] == {"pencere": 3}
    assert "metrics" in data
    assert "benchmark" in data
    assert "equity" in data
    assert "benchmark_equity" in data
    assert "trades" in data
    assert "lookahead" in data
    assert data["trials"] == 1
    assert count_trials(str(results_db), "gelistirme", source="ekran") == 1


def test_strategy_test_security_origin(client):
    code = """@strateji(ad="B")
def b(f, g, p): return f.close > 0, False"""
    res = client.post(
        "/api/strategy/test",
        json={"code": code, "symbol": "AAPL"},
        headers={"Origin": "http://evil.com"},
    )
    assert res.status_code == 403


def test_strategy_test_security_host(tmp_path, source):
    app = create_app(source=source, store_root=tmp_path)
    bad_client = TestClient(app, base_url="http://evil.com")
    res = bad_client.post("/api/strategy/test", json={"code": "x", "symbol": "AAPL"})
    assert res.status_code == 403


def test_strategy_test_invalid_timeframe(client):
    code = """@strateji(ad="Basit")
def basit(f, g, p): return f.close > 0, False"""
    res = client.post(
        "/api/strategy/test",
        json={"code": code, "symbol": "AAPL", "timeframe": "1h"},
        headers=HEADERS,
    )
    assert res.status_code == 400
    assert "günlük" in res.json()["detail"]


def test_strategy_test_bad_code(client):
    res = client.post("/api/strategy/test", json={"code": "import os", "symbol": "THYAO.IS"}, headers=HEADERS)
    assert res.status_code == 400
    assert "İzin verilmeyen içe aktarma" in res.json()["detail"]


def test_strategy_test_unknown_symbol(client):
    res = client.post("/api/strategy/test", json={"code": MA_CODE, "symbol": "YOKBOYLE"}, headers=HEADERS)
    assert res.status_code == 404


def test_strategy_test_form_post_rejected(client):
    res = client.post(
        "/api/strategy/test",
        content="code=x&symbol=THYAO.IS",
        headers={**HEADERS, "Content-Type": "application/x-www-form-urlencoded"},
    )
    assert res.status_code in (400, 415, 422)


def test_strategy_test_lookahead(client):
    code = """
@strateji(ad="Lookahead")
def bakici(f, g, p):
    y = f.close.shift(-1)
    return (y > f.close).fillna(False), (y < f.close).fillna(False)
"""
    res = client.post("/api/strategy/test", json={"code": code, "symbol": "THYAO.IS"}, headers=HEADERS)
    assert res.status_code == 200
    data = res.json()
    assert len(data["lookahead"]) > 0
