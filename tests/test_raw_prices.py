"""Düzeltilmemiş (ham) kapanış (Yağız 11.12, altyapı taraması 5. madde): seviye kuralları geçmişte doğru ölçülsün.

Düzeltilmiş fiyat (temettü + bölünme) getiri için doğrudur ama geçmişteki fiyat seviyesini değiştirir: "fiyat 100 TL'yi
geçerse" kuralı eski yıllarda o gün ekranda görülen fiyata bakmalı. Kaynak (Yahoo, `auto_adjust=False`) aynı istekte
bölünmeye göre düzeltilmiş OHLC, temettü de eklenmiş "Adj Close" ve bölünme oranlarını verir:
- düzeltilmiş OHLC = OHLC × (Adj Close / Close) (yfinance `auto_adjust` ile aynı hesap; eski veriyle aynı sonuç)
- `raw_close` = Close × o günden SONRAKİ bütün bölünme oranlarının çarpımı (o gün işlem gören fiyat)
Önbellekte `raw_close` sütunu yoksa sembol bir kez baştan indirilir. Ağa çıkılmaz.
"""

import numpy as np
import pandas as pd
import pytest

from vela.data.loader import from_yahoo, load_prices
from vela.data.quality import clean_prices
from vela.data.store import read_prices, resample_prices, write_prices

DAYS = pd.bdate_range("2024-01-01", periods=6)


def yahoo_frame():
    """2:1 bölünme 4. günde (2024-01-04), 2. günde hisse başı 1 temettü (Yahoo biçimi, büyük harf sütunlar)."""
    close = pd.Series([50.0, 51.0, 52.0, 53.0, 54.0, 55.0], index=DAYS)  # bölünmeye göre düzeltilmiş
    adj = close * pd.Series([0.98, 0.98, 1.0, 1.0, 1.0, 1.0], index=DAYS)  # temettü öncesi günler düşük
    return pd.DataFrame({"Open": close - 1, "High": close + 1, "Low": close - 2, "Close": close, "Adj Close": adj,
                         "Volume": 1000.0, "Dividends": [0, 1.0, 0, 0, 0, 0],
                         "Stock Splits": [0, 0, 0, 2.0, 0, 0]}, index=DAYS)


def test_from_yahoo_adjusts_like_auto_adjust_and_keeps_raw_close():
    out = from_yahoo(yahoo_frame())
    raw = yahoo_frame()
    ratio = raw["Adj Close"] / raw["Close"]
    assert list(out.columns) == ["open", "high", "low", "close", "volume", "raw_close"]
    np.testing.assert_allclose(out["close"], raw["Adj Close"])
    np.testing.assert_allclose(out["open"], raw["Open"] * ratio)
    np.testing.assert_allclose(out["high"], raw["High"] * ratio)
    np.testing.assert_allclose(out["low"], raw["Low"] * ratio)
    # bölünme günü ve sonrası aynı; öncesi o gün işlem gören fiyat (×2)
    assert out["raw_close"].tolist() == [100.0, 102.0, 104.0, 53.0, 54.0, 55.0]


def test_from_yahoo_without_splits_column():
    raw = yahoo_frame().drop(columns=["Stock Splits", "Dividends"])
    out = from_yahoo(raw)
    assert out["raw_close"].tolist() == raw["Close"].tolist()


def ohlcv(days, close):
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1.0}, index=days)


def test_old_cache_without_raw_close_is_downloaded_once(tmp_path):
    days = pd.bdate_range("2024-01-01", periods=10)
    old = ohlcv(days, np.arange(10.0) + 10)
    old.to_csv(tmp_path / "AAA.csv")
    (tmp_path / "AAA.json").write_text('{"start": "2024-01-01", "end": "2024-01-13"}', encoding="utf-8")
    calls = []

    def source(ticker, start, end):
        calls.append((start, end))
        return ohlcv(days, np.arange(10.0) + 10).assign(raw_close=np.arange(10.0) + 20)

    first = load_prices("AAA", "2024-01-01", "2024-01-13", source=source, cache_dir=str(tmp_path))
    assert calls == [("2024-01-01", "2024-01-13")]  # bütün aralık bir kez
    assert first["raw_close"].tolist() == (np.arange(10.0) + 20).tolist()
    again = load_prices("AAA", "2024-01-01", "2024-01-13", source=source, cache_dir=str(tmp_path))
    assert len(calls) == 1  # artık önbellekten
    pd.testing.assert_frame_equal(again, first, check_freq=False)


def test_source_without_raw_close_is_not_downloaded_again(tmp_path):
    days = pd.bdate_range("2024-01-01", periods=5)
    calls = []

    def source(ticker, start, end):
        calls.append(start)
        return ohlcv(days, np.arange(5.0) + 1)

    first = load_prices("BBB", "2024-01-01", "2024-01-06", source=source, cache_dir=str(tmp_path))
    load_prices("BBB", "2024-01-01", "2024-01-06", source=source, cache_dir=str(tmp_path))
    assert len(calls) == 1
    assert "raw_close" not in first.columns  # kaynak ham fiyat vermedi: sütun yok, eski biçim


def test_store_and_resample_keep_raw_close(tmp_path):
    days = pd.bdate_range("2024-01-01", periods=10)
    df = ohlcv(days, np.arange(10.0) + 10).assign(raw_close=np.arange(10.0) + 100)
    write_prices("AAA", df, root=tmp_path)
    back = read_prices("AAA", root=tmp_path)
    assert back["raw_close"].tolist() == df["raw_close"].tolist()
    weekly = resample_prices(df, "1w")
    assert weekly["raw_close"].tolist() == [104.0, 109.0]  # haftanın son günü


def test_unit_break_fix_also_converts_raw_close():
    days = pd.bdate_range("2005-01-01", periods=4)
    df = pd.DataFrame({"open": [1000.0, 1000.0, 1.0, 1.0], "high": [1000.0, 1000.0, 1.0, 1.0],
                       "low": [1000.0, 1000.0, 1.0, 1.0], "close": [1000.0, 1000.0, 1.0, 1.0], "volume": 1.0,
                       "raw_close": [2000.0, 2000.0, 2.0, 2.0]}, index=days)
    cleaned, notes = clean_prices(df)
    assert cleaned["close"].tolist() == [1.0, 1.0, 1.0, 1.0]
    assert cleaned["raw_close"].tolist() == pytest.approx([2.0, 2.0, 2.0, 2.0])
    assert notes


def test_strategy_sees_raw_close_for_level_rules():
    from vela.strategies.python_strategy import compile_strategy
    days = pd.bdate_range("2024-01-01", periods=4)
    # düzeltilmiş kapanış 50'nin altında; o gün işlem gören fiyat (bölünme öncesi) 100'ün üstünde
    prices = ohlcv(days, np.array([48.0, 49.0, 50.0, 51.0])).assign(raw_close=[96.0, 98.0, 100.5, 51.0])
    code = ('@strateji(ad="Seviye")\ndef s(f, g, p):\n'
            '    return f.raw_close > 100, f.raw_close < 100\n')
    assert compile_strategy(code).positions(prices).tolist() == [0, 0, 1, 0]
    # ham fiyatı olmayan veride düzeltilmiş kapanış kullanılır (eski davranış)
    assert compile_strategy(code).positions(ohlcv(days, np.array([99.0, 101.0, 99.0, 101.0]))).tolist() == [0, 1, 0, 1]


def test_clean_candles_keeps_raw_close_and_chart_json_unchanged():
    from vela.web.app import candles_to_json, clean_candles
    days = pd.bdate_range("2024-01-01", periods=3)
    df = ohlcv(days, np.array([1.0, 2.0, 3.0])).assign(raw_close=[2.0, np.nan, 6.0])
    cleaned = clean_candles(df)
    assert cleaned["raw_close"].iloc[[0, 2]].tolist() == [2.0, 6.0]
    assert len(cleaned) == 3  # ham fiyatı boş gün atılmaz
    assert set(candles_to_json(df)[0]) == {"time", "open", "high", "low", "close", "volume"}


def test_from_yahoo_uses_full_split_history_for_past_windows():
    # pencere 3 günde bitiyor; 2:1 bölünme penceredeki 4. günde, 3:1 bölünme pencereden SONRA (tabloda yok)
    window = yahoo_frame().iloc[:3]
    splits = pd.Series([2.0, 3.0], index=pd.to_datetime(["2024-01-04", "2024-06-03"]).tz_localize("America/New_York"))
    out = from_yahoo(window, splits)
    assert out["raw_close"].tolist() == [300.0, 306.0, 312.0]  # ×2 ×3


def test_from_yahoo_missing_columns_left_for_normalize():
    out = from_yahoo(pd.DataFrame({"Adj Close": [1.0]}, index=DAYS[:1]))
    assert list(out.columns) == ["adj close"]
    with pytest.raises(ValueError, match="eksik"):
        load_prices("ZZZ", "2024-01-01", "2024-01-02", source=lambda *a: out, cache_dir=None)


def legacy_cache(tmp_path, ticker="AAA"):
    days = pd.bdate_range("2024-01-01", periods=10)
    ohlcv(days, np.arange(10.0) + 10).to_csv(tmp_path / f"{ticker}.csv")
    (tmp_path / f"{ticker}.json").write_text('{"start": "2024-01-01", "end": "2024-01-13"}', encoding="utf-8")
    return days


def test_migration_downloads_whole_cached_span(tmp_path):
    days = legacy_cache(tmp_path)
    calls = []

    def source(ticker, start, end):
        calls.append((start, end))
        return ohlcv(days, np.arange(10.0) + 10).assign(raw_close=np.arange(10.0) + 20)

    narrow = load_prices("AAA", "2024-01-08", "2024-01-10", source=source, cache_dir=str(tmp_path))
    assert calls == [("2024-01-01", "2024-01-13")]  # isteğin değil önbelleğin bütün aralığı
    assert len(narrow) == 2
    load_prices("AAA", "2024-01-01", "2024-01-13", source=source, cache_dir=str(tmp_path))
    assert len(calls) == 1


def test_migration_offline_returns_old_cache(tmp_path):
    legacy_cache(tmp_path)

    def offline(ticker, start, end):
        raise OSError("ağ yok")

    old = load_prices("AAA", "2024-01-01", "2024-01-13", source=offline, cache_dir=str(tmp_path))
    assert len(old) == 10 and "raw_close" not in old.columns
    with pytest.raises(OSError):  # önbellekte olmayan aralık: hata eskisi gibi
        load_prices("AAA", "2023-12-01", "2024-01-13", source=offline, cache_dir=str(tmp_path))


def test_raw_close_gaps_use_nearest_ratio_and_weekly_keeps_raw():
    from vela.indicators.timeframe import higher_bars
    from vela.strategies.python_strategy import ProxyF
    days = pd.bdate_range("2024-01-01", periods=10)
    prices = ohlcv(days, np.full(10, 50.0)).assign(raw_close=[100.0, np.nan, 100.0] + [100.0] * 7)
    assert ProxyF(prices).raw_close.tolist() == [100.0] * 10  # boş gün ×2 oranıyla, 50'ye düşmez
    weekly = higher_bars(prices, "1w")
    assert weekly["raw_close"].tolist() == [100.0, 100.0]


def test_from_yahoo_last_day_without_adj_close_keeps_prices():
    """12.12 sembol kontrolü: Yahoo gün kapandıktan sonra son satırın "Adj Close"unu bir süre boş verir (Close dolu).

    Eskiden oran boş kalıyordu: son günün düzeltilmiş OHLC'si boş, grafik o günü göstermiyor, raw_close/close boş.
    Son günden sonra bilinen olay yoktur: oran 1 (düzeltilmiş = ham fiyat). Aradaki boş oran sonraki günün oranını alır.
    """
    raw = yahoo_frame()
    raw.loc[DAYS[-1], "Adj Close"] = np.nan
    raw.loc[DAYS[0], "Adj Close"] = np.nan
    out = from_yahoo(raw)
    assert not out[["open", "high", "low", "close", "raw_close"]].isna().any().any()
    assert out["close"].iloc[-1] == 55.0 and out["raw_close"].iloc[-1] == 55.0
    assert out["open"].iloc[-1] == 54.0
    assert out["close"].iloc[0] == pytest.approx(50.0 * 0.98)  # 2. günün oranı (temettü sonraki günde değil)


def test_from_yahoo_drops_rows_without_price():
    """Kapanışı da boş olan satır (Yahoo'nun yarım canlı satırı) atılır: depoda son gün fiyatsız kalmaz."""
    raw = yahoo_frame()
    raw.loc[DAYS[-1], ["Open", "High", "Low", "Close", "Adj Close"]] = np.nan
    out = from_yahoo(raw)
    assert out.index[-1] == DAYS[-2]
    assert out["raw_close"].iloc[-1] / out["close"].iloc[-1] == 1.0
