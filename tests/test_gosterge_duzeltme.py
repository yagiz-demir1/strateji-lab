"""11.12 (G-232): ikinci paketteki iki hatanın düzeltmesi.

1. Tarihsel oynaklık gün içi grafikte geleceğe bakıyordu: yıllıklaştırma için günlük mum sayısı bütün serinin
   medyanından bulunuyordu (yarım kalan son gün geçmiş değerleri değiştiriyordu).
2. Pivot aylık grafikte varsayılan (haftalık) dönemle hiç çizilmiyordu; VWAP haftalık grafikte haftalık dönemle her
   mumda sıfırlanıp tipik fiyata eşit kalıyordu. Artık dönem mumdan kısaysa bir üst dönem (mumun kendi dönemi) kullanılır.
"""

import math

import numpy as np
import pandas as pd
import pytest

from vela.indicators import registry
from vela.indicators.extra import hist_vol, pivot, vwap


def _hourly(days=12, per_day=8, seed=3):
    stamps = [pd.Timestamp("2026-11-02 10:00") + pd.Timedelta(days=d) + pd.Timedelta(hours=h)
              for d in range(days) for h in range(per_day)]
    idx = pd.DatetimeIndex([s for s in stamps if s.weekday() < 5][per_day - 2:])  # veri ilk günün sonundan başlar
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(idx))))
    return pd.DataFrame({"open": close, "high": close * 1.01, "low": close * 0.99, "close": close,
                         "volume": rng.integers(100, 1000, len(idx)).astype(float)}, index=idx)


def _monthly(n=36, seed=5):
    idx = pd.date_range("2022-01-31", periods=n, freq="ME")
    rng = np.random.default_rng(seed)
    close = 100 + rng.normal(0, 3, n).cumsum()
    return pd.DataFrame({"open": close, "high": close + 2, "low": close - 2, "close": close,
                         "volume": rng.integers(100, 1000, n).astype(float)}, index=idx)


def _assert_causal(name, prices, cuts):
    full = registry.compute(name, prices)
    for cut in cuts:
        part = registry.compute(name, prices.iloc[:cut])
        pd.testing.assert_frame_equal(part, full.iloc[:cut], check_exact=True, check_freq=False)


def test_historical_volatility_does_not_look_ahead_on_hourly_bars():
    prices = _hourly()
    _assert_causal("hv", prices, [24, 30, 43, 50, 61])  # yarım günde kesilir


def test_hourly_volatility_uses_bars_per_completed_day():
    prices = _hourly()
    returns = np.log(prices["close"] / prices["close"].shift(1))
    expected = returns.iloc[-20:].std(ddof=1) * math.sqrt(8 * 252) * 100
    assert hist_vol(prices["close"], 20).iloc[-1] == pytest.approx(expected)


def test_daily_volatility_is_unchanged():
    idx = pd.bdate_range("2024-01-01", periods=60)
    close = pd.Series(100 * np.exp(np.cumsum(np.r_[0.0, [0.01, -0.01] * 29, 0.01])), index=idx)
    returns = np.log(close / close.shift(1))
    expected = returns.iloc[-20:].std(ddof=1) * math.sqrt(252) * 100
    assert hist_vol(close, 20).iloc[-1] == pytest.approx(expected)


def test_pivot_on_monthly_bars_uses_the_previous_month():
    prices = _monthly()
    result = pivot(prices["high"], prices["low"], prices["close"], period=1)  # haftalık istenir, mum aylık
    assert result["p"].iloc[2:].notna().all()
    previous = prices.iloc[-2]
    assert result["p"].iloc[-1] == pytest.approx((previous["high"] + previous["low"] + previous["close"]) / 3)


def test_vwap_on_weekly_bars_accumulates_within_the_month():
    idx = pd.DatetimeIndex(["2026-11-06", "2026-11-13", "2026-11-20", "2026-12-04"])  # Cuma kapanışları
    one = pd.Series([10.0, 20.0, 30.0, 40.0], idx)
    result = vwap(one, one, one, pd.Series([1.0, 1.0, 2.0, 1.0], idx), period=1)
    assert list(result) == pytest.approx([10.0, 15.0, 22.5, 40.0])


def test_pivot_and_vwap_stay_causal_on_coarse_bars():
    _assert_causal("pivot", _monthly(), [5, 13, 30])
    _assert_causal("vwap", _monthly(), [5, 13, 30])
    _assert_causal("pivot", _hourly(), [24, 30, 43, 61])


def test_partial_first_day_does_not_lower_hourly_volatility():
    prices = _hourly()  # ilk gün 2 mum, sonra günde 8
    first_full_day = prices.index.normalize() == prices.index.normalize()[2]
    returns = np.log(prices["close"] / prices["close"].shift(1))
    i = int(np.flatnonzero(first_full_day)[-1])  # 2. günün son mumu (henüz biten tam gün yok)
    expected = returns.iloc[i - 4:i + 1].std(ddof=1) * math.sqrt(8 * 252) * 100
    assert hist_vol(prices["close"], 5).iloc[i] == pytest.approx(expected)


def test_daily_pivot_before_1970_uses_the_previous_trading_day():
    idx = pd.bdate_range("1965-03-01", periods=10)  # Pazartesi başlar
    close = pd.Series(np.arange(10.0, 20.0), idx)
    result = pivot(close + 1, close - 1, close, period=0)
    monday = idx.get_loc(pd.Timestamp("1965-03-08"))
    assert result["p"].iloc[monday] == pytest.approx(close.iloc[monday - 1])  # cuma: (Y + D + K) / 3 = K

