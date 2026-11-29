"""G-074: Web arka ucu (FastAPI): sembol listesi ve mum API'si.

Testler internete çıkmaz: sahte fiyat kaynağı ve geçici veri deposu kullanılır.
"""

import mimetypes

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from stratlab.data.symbols import load_symbols
from stratlab.web.app import create_app


def fake_prices():
    """2024-01-01 (pazartesi) ile 2024-01-12 arası 10 iş günü; kapanış 100, 101, ..., 109."""
    index = pd.bdate_range("2024-01-01", periods=10, name="date")
    close = pd.Series([100.0 + i for i in range(10)], index=index)
    return pd.DataFrame({"open": close - 0.5, "high": close + 1, "low": close - 1, "close": close,
                         "volume": 1000.0})


class CountingSource:
    """load_prices'ın beklediği biçimde sahte kaynak; kaç kez çağrıldığını sayar."""

    def __init__(self, data=None, error=None):
        self.calls = 0
        self.data = fake_prices() if data is None else data
        self.error = error

    def __call__(self, ticker, start, end):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.data


@pytest.fixture
def source():
    return CountingSource()


@pytest.fixture
def client(source, tmp_path):
    return TestClient(create_app(source=source, store_root=tmp_path / "depo"))


def test_symbols_list_in_file_order_with_fields(client):
    response = client.get("/api/symbols")
    assert response.status_code == 200
    data = response.json()
    expected = load_symbols()
    assert [row["symbol"] for row in data] == expected["symbol"].tolist()
    thy = next(row for row in data if row["symbol"] == "THYAO.IS")
    assert thy == {"symbol": "THYAO.IS", "name": "Türk Hava Yolları", "group": "bist", "exchange": "BIST",
                   "currency": "TRY", "asset_class": "hisse", "sector": "Ulaştırma",
                   "indices": ["BIST30", "BIST100"]}


def test_daily_candles_values_order_and_unix_time(client):
    response = client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1d"})
    assert response.status_code == 200
    data = response.json()
    assert (data["symbol"], data["timeframe"], data["currency"], data["name"]) == ("AAPL", "1d", "USD", "Apple")
    candles = data["candles"]
    assert len(candles) == 10
    assert candles[0] == {"time": 1704067200, "open": 99.5, "high": 101.0, "low": 99.0, "close": 100.0,
                          "volume": 1000.0}  # 2024-01-01 00:00 UTC
    times = [c["time"] for c in candles]
    assert times == sorted(times)
    assert candles[-1]["close"] == 109.0


def test_weekly_candles(client):
    data = client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1w"}).json()
    candles = data["candles"]
    assert len(candles) == 2
    # Haftanın mumu o haftanın son işlem günüyle (5 Ocak cuma) tarihlenir.
    assert candles[0]["time"] == 1704412800
    assert (candles[0]["open"], candles[0]["high"], candles[0]["low"], candles[0]["close"]) == (99.5, 105.0, 99.0, 104.0)
    assert candles[0]["volume"] == 5000.0


def test_missing_symbol_is_downloaded_once_then_read_from_store(client, source, tmp_path):
    assert client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1d"}).status_code == 200
    assert source.calls == 1
    assert (tmp_path / "depo" / "1d").is_dir()
    assert client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1w"}).status_code == 200
    assert client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1d"}).status_code == 200
    assert source.calls == 1


def test_unknown_symbol_is_404(client):
    response = client.get("/api/candles", params={"symbol": "BOYLE_BIR_SEMBOL_YOK", "timeframe": "1d"})
    assert response.status_code == 404
    assert "BOYLE_BIR_SEMBOL_YOK" in response.json()["detail"]


@pytest.mark.parametrize("timeframe", ["5m", "", "1y"])
def test_unknown_timeframe_is_400(client, timeframe):
    response = client.get("/api/candles", params={"symbol": "AAPL", "timeframe": timeframe})
    assert response.status_code == 400


@pytest.mark.parametrize("timeframe", ["1h", "2h", "4h"])
def test_hourly_timeframes_are_not_open_yet(client, timeframe):
    response = client.get("/api/candles", params={"symbol": "AAPL", "timeframe": timeframe})
    assert response.status_code == 400
    assert "saatlik" in response.json()["detail"].lower()


def test_source_error_is_502(tmp_path):
    client = TestClient(create_app(source=CountingSource(error=ConnectionError("bağlantı yok")),
                                   store_root=tmp_path / "depo"))
    response = client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1d"})
    assert response.status_code == 502
    assert "AAPL" in response.json()["detail"]


def test_javascript_is_served_as_javascript():
    # Windows kayıt defteri .js'yi text/plain yapabiliyor; o zaman tarayıcı modülleri yüklemez.
    create_app()
    assert mimetypes.guess_type("app.js")[0] == "text/javascript"
    assert mimetypes.guess_type("lib.mjs")[0] == "text/javascript"
