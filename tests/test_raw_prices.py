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
