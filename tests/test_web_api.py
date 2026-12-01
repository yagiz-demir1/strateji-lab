"""G-074, G-078, G-082: Web arka ucu (FastAPI): sembol listesi, mum, gösterge ve saatlik veri API'si.

Testler internete çıkmaz: sahte fiyat kaynakları ve geçici veri deposu kullanılır.
"""

import mimetypes
import os
import pandas as pd
import pytest
from fastapi.testclient import TestClient

import stratlab.data.intraday as intraday
from stratlab.data.symbols import load_symbols
from stratlab.web.app import create_app

IST = "Europe/Istanbul"


def fake_prices():
    """2024-01-01 (pazartesi) ile 2024-01-12 arası 10 iş günü; kapanış 100, 101, ..., 109."""
    index = pd.bdate_range("2024-01-01", periods=10, name="date")
    close = pd.Series([100.0 + i for i in range(10)], index=index)
    return pd.DataFrame({"open": close - 0.5, "high": close + 1, "low": close - 1, "close": close,
                         "volume": 1000.0})


def two_bist_days_hourly():
    """2–3 Kasım 2026, 10:00–17:00 arası 8'er saatlik mum (İstanbul saati)."""
    index = pd.DatetimeIndex([pd.Timestamp(f"2026-11-0{day} {hour}:00", tz=IST)
                              for day in (2, 3) for hour in range(10, 18)])
    base = pd.Series([100.0 + i for i in range(len(index))], index=index, dtype=float)
    return pd.DataFrame({"open": base, "high": base + 0.5, "low": base - 0.5, "close": base + 0.25,
                         "volume": pd.Series([10.0 * (i + 1) for i in range(len(index))], index=index)})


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


class HourlySource:
    """load_hourly'nin beklediği biçimde sahte saatlik kaynak; çağrı sayısını tutar."""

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
def client(source, hourly_source, tmp_path):
    return TestClient(create_app(source=source, store_root=tmp_path / "depo", hourly_source=hourly_source))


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


def test_source_error_is_502(tmp_path):
    source = CountingSource(error=ConnectionError("kaynak kapalı"))
    client = TestClient(create_app(source=source, store_root=tmp_path / "depo"))
    response = client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1d"})
    assert response.status_code == 502
    assert "AAPL" in response.json()["detail"]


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
    # G-082 ile saatlik zaman dilimleri açıldı; artık 400 değil 200 döner.
    response = client.get("/api/candles", params={"symbol": "THYAO.IS", "timeframe": timeframe})
    assert response.status_code == 200


def test_hourly_candles_and_timeframe_counts(tmp_path):
    h_source = HourlySource()
    client = TestClient(create_app(source=CountingSource(), store_root=tmp_path / "depo", hourly_source=h_source))
    res_4h = client.get("/api/candles", params={"symbol": "THYAO.IS", "timeframe": "4h"})
    assert res_4h.status_code == 200
    data_4h = res_4h.json()
    assert len(data_4h["candles"]) == 4
    assert data_4h["timeframe"] == "4h"
    assert h_source.calls == 1

    res_1h = client.get("/api/candles", params={"symbol": "THYAO.IS", "timeframe": "1h"})
    assert len(res_1h.json()["candles"]) == 16
    # 1 saat geçmediği için tekrar kaynak çağrılmaz.
    assert h_source.calls == 1


def test_daily_candles_do_not_call_hourly_source(tmp_path):
    h_source = HourlySource()
    c_source = CountingSource()
    client = TestClient(create_app(source=c_source, store_root=tmp_path / "depo", hourly_source=h_source))
    client.get("/api/candles", params={"symbol": "THYAO.IS", "timeframe": "1d"})
    assert c_source.calls == 1
    assert h_source.calls == 0


def test_hourly_source_error_behavior(tmp_path):
    store_root = tmp_path / "depo"
    err_source = HourlySource(error=ConnectionError("saatlik bağlantı hatası"))
    client = TestClient(create_app(source=CountingSource(), store_root=store_root, hourly_source=err_source))
    # Depoda saatlik veri yoksa 502
    res = client.get("/api/candles", params={"symbol": "THYAO.IS", "timeframe": "1h"})
    assert res.status_code == 502
    assert "THYAO.IS" in res.json()["detail"]

    # Depoya eski veri koyalım ve dosyaları eskitelim
    intraday.update_hourly_store(["THYAO.IS"], source=lambda s: two_bist_days_hourly(), root=store_root)
    for path in store_root.rglob("*"):
        if path.is_file():
            os.utime(path, (0, 0))

    res_old = client.get("/api/candles", params={"symbol": "THYAO.IS", "timeframe": "4h"})
    assert res_old.status_code == 200
    assert len(res_old.json()["candles"]) == 4
    assert "güncellenemedi" in res_old.json()["warning"]


def test_javascript_is_served_as_javascript():
    # Windows kayıt defteri .js'yi text/plain yapabiliyor; o zaman tarayıcı modülleri yüklemez.
    create_app()
    assert mimetypes.guess_type("app.js")[0] == "text/javascript"
    assert mimetypes.guess_type("lib.mjs")[0] == "text/javascript"


# --- G-078: Gösterge API Testleri ------------------------------------------------------------------

def test_indicators_list_endpoint(client):
    response = client.get("/api/indicators")
    assert response.status_code == 200
    items = response.json()
    names = [i["name"] for i in items]
    assert "rsi" in names
    assert "sma" in names
    rsi = next(i for i in items if i["name"] == "rsi")
    assert rsi["title"] == "Göreceli Güç Endeksi"
    assert rsi["display"] == "panel"
    assert rsi["levels"] == [30, 70]
    assert "window" in rsi["params"]


def test_indicator_calculation_rsi_with_defaults(client):
    # 10 günlük veri ile RSI(14) hepsi NaN olmalı.
    response = client.get("/api/indicator", params={"symbol": "AAPL", "name": "rsi"})
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "rsi"
    assert data["params"] == {"window": 14}
    assert len(data["series"]) == 1
    assert data["series"][0]["output"] == "rsi"
    assert data["series"][0]["points"] == []


def test_indicator_calculation_sma_with_params(client):
    # SMA(5) için ilk 4 gün NaN, 5. günden itibaren değer gelmeli.
    response = client.get("/api/indicator", params={"symbol": "AAPL", "name": "sma", "window": 5})
    assert response.status_code == 200
    data = response.json()
    assert data["params"] == {"window": 5}
    pts = data["series"][0]["points"]
    assert len(pts) == 6  # 10 gün - 4 gün ısınma
    assert pts[0]["value"] == pytest.approx(102.0)  # (100+101+102+103+104)/5


def test_indicator_calculation_macd_multi_outputs(client):
    response = client.get("/api/indicator", params={"symbol": "AAPL", "name": "macd"})
    assert response.status_code == 200
    data = response.json()
    assert [s["output"] for s in data["series"]] == ["macd", "signal", "hist"]


def test_indicator_weekly_timeframe(client):
    response = client.get("/api/indicator", params={"symbol": "AAPL", "name": "sma", "timeframe": "1w", "window": 2})
    assert response.status_code == 200
    data = response.json()
    assert data["timeframe"] == "1w"
    # 2 haftalık veri, SMA(2) sadece son haftada değer verir.
    assert len(data["series"][0]["points"]) == 1


@pytest.mark.parametrize(("params", "status", "msg"), [
    ({"name": "yok_boyle_gosterge"}, 400, "Bilinmeyen gösterge"),
    ({"name": "rsi", "window": "1"}, 400, "en az"),
    ({"name": "rsi", "pencere": "14"}, 400, "Bilinmeyen parametre"),
    ({"name": "rsi", "window": "abc"}, 400, "window"),
])
def test_indicator_error_cases(client, params, status, msg):
    query = {"symbol": "AAPL", **params}
    response = client.get("/api/indicator", params=query)
    assert response.status_code == status
    assert msg.lower() in response.json()["detail"].lower()


def test_indicator_unknown_symbol_404(client):
    response = client.get("/api/indicator", params={"symbol": "HATA", "name": "rsi"})
    assert response.status_code == 404


# --- Kontrol (29.11 akşamı): gerçek veride bozulabilecek yerler -------------------------------------


def test_rows_with_missing_prices_are_skipped_and_json_is_valid(tmp_path):
    data = fake_prices()
    data.iloc[3, data.columns.get_loc("open")] = float("nan")  # Yahoo bazen tek hücreyi boş verir
    data.iloc[5] = float("nan")  # bütün satır boş (ör. tatil)
    client = TestClient(create_app(source=CountingSource(data), store_root=tmp_path / "depo"))
    response = client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1d"})
    assert response.status_code == 200
    closes = [c["close"] for c in response.json()["candles"]]
    assert closes == [100.0, 101.0, 102.0, 104.0, 106.0, 107.0, 108.0, 109.0]


def test_candles_are_sorted_and_unique():
    from stratlab.web.app import candles_to_json

    data = fake_prices().iloc[[2, 0, 1, 1]]  # karışık sıra ve tekrar eden gün
    data.iloc[3, data.columns.get_loc("close")] = 999.0  # tekrarın sonuncusu geçerli
    times = [c["time"] for c in candles_to_json(data)]
    assert times == sorted(set(times)) and len(times) == 3
    assert candles_to_json(data)[1]["close"] == 999.0


def make_store_old(store_root, symbol="AAPL", hours=7):
    import time
    import urllib.parse

    path = store_root / "1d" / f"{urllib.parse.quote(symbol, safe='')}.parquet"
    old = time.time() - hours * 3600
    os.utime(path, (old, old))


def test_old_store_data_is_refreshed(tmp_path, monkeypatch):
    import stratlab.web.app as web_app

    longer = pd.concat([fake_prices(), fake_prices().iloc[[-1]].set_axis([pd.Timestamp("2024-01-15")])])
    longer.iloc[-1, longer.columns.get_loc("close")] = 120.0
    source = CountingSource(fake_prices())
    store = tmp_path / "depo"
    client = TestClient(create_app(source=source, store_root=store))
    monkeypatch.setattr(web_app, "today", lambda: pd.Timestamp("2024-01-12").date())
    assert len(client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1d"}).json()["candles"]) == 10

    # Depo yeni (6 saatten genç): ertesi gün de olsa tekrar indirilmez.
    monkeypatch.setattr(web_app, "today", lambda: pd.Timestamp("2024-01-15").date())
    client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1d"})
    assert source.calls == 1

    # Depo eski: yeni günler indirilir ve grafiğe gelir.
    make_store_old(store)
    source.data = longer
    candles = client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1d"}).json()["candles"]
    assert source.calls == 2
    assert len(candles) == 11 and candles[-1]["close"] == 120.0


def test_failed_refresh_serves_stored_data_with_warning(tmp_path, monkeypatch):
    import stratlab.web.app as web_app

    source = CountingSource()
    store = tmp_path / "depo"
    client = TestClient(create_app(source=source, store_root=store))
    monkeypatch.setattr(web_app, "today", lambda: pd.Timestamp("2024-01-12").date())
    client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1d"})
    make_store_old(store)
    monkeypatch.setattr(web_app, "today", lambda: pd.Timestamp("2024-01-20").date())
    source.error = ConnectionError("bağlantı yok")
    response = client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1d"})
    assert response.status_code == 200
    data = response.json()
    assert len(data["candles"]) == 10
    assert "güncellenemedi" in data["warning"]


def test_fresh_response_has_no_warning(client):
    assert client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1d"}).json()["warning"] is None


def test_simultaneous_first_requests_download_once(tmp_path):
    import threading
    import time

    class SlowSource(CountingSource):
        def __call__(self, ticker, start, end):
            time.sleep(0.3)
            return super().__call__(ticker, start, end)

    source = SlowSource()
    client = TestClient(create_app(source=source, store_root=tmp_path / "depo"))
    statuses = []

    def request():
        statuses.append(client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1d"}).status_code)

    threads = [threading.Thread(target=request) for _ in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert statuses == [200, 200, 200]
    assert source.calls == 1


def test_indicator_uses_the_same_cleaned_candles_as_the_chart(tmp_path):
    """Ham veride tekrar eden gün ve boş kapanış varken de göstergenin her noktası bir mumun zamanında (inceleme)."""
    def dirty(ticker, start, end):
        index = pd.DatetimeIndex(list(pd.bdate_range("2025-01-01", periods=40)) + [pd.Timestamp("2025-01-10")],
                                 name="date")
        close = pd.Series([100.0 + i for i in range(41)], index=index)
        close.iloc[5] = float("nan")
        return pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 1.0})

    client = TestClient(create_app(source=dirty, store_root=tmp_path))
    candles = client.get("/api/candles", params={"symbol": "AAPL", "timeframe": "1d"}).json()["candles"]
    body = client.get("/api/indicator", params={"symbol": "AAPL", "timeframe": "1d", "name": "sma",
                                                "window": "3"}).json()
    times = [p["time"] for p in body["series"][0]["points"]]
    candle_times = [c["time"] for c in candles]
    assert set(times) <= set(candle_times) and times == sorted(times)
    assert len(times) == len(candle_times) - 2  # 3 günlük ortalama: ilk 2 mum boş
