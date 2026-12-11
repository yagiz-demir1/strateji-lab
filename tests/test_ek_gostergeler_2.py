"""11.12 (Yağız, G-200): ikinci gösterge paketi.

VWAP, Pivot noktaları, Bollinger %B ve bant genişliği, Chandelier çıkışı, Sıkışma, Tarihsel oynaklık, KAMA, Z-skor,
Doğrusal regresyon kanalı, A/D çizgisi. Her biri elle hesaplanabilen küçük örnekle denetlenir. Geleceğe bakmama
testi (test_no_lookahead.py) kayıttaki her göstergeyi kendiliğinden kapsar.
"""

import math

import numpy as np
import pandas as pd
import pytest

from vela.indicators import registry
from vela.indicators.extra import (
    ad_line, bollinger_b, bollinger_width, chandelier, hist_vol, kama, linreg, pivot, squeeze, vwap, zscore,
)
from vela.indicators.formula import evaluate, parse_formula

NEW = {"vwap", "pivot", "bollinger_b", "bollinger_width", "chandelier", "squeeze", "hv", "kama", "zscore",
       "linreg", "ad"}


def _prices(n=300, seed=7, start="2024-01-01"):
    rng = np.random.default_rng(seed)
    close = 100 + rng.normal(0, 1, n).cumsum()
    return pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close,
                         "volume": rng.integers(1000, 5000, n).astype(float)},
                        index=pd.bdate_range(start, periods=n))


def test_new_indicators_are_registered_with_titles():
    assert NEW <= set(registry.names())
    for name in NEW:
        definition = registry.get(name)
        assert definition.title and definition.display in ("fiyat", "panel") and definition.outputs


@pytest.mark.parametrize("name", sorted(NEW))
def test_registry_computes_each_new_indicator(name):
    prices = _prices()
    result = registry.compute(name, prices)
    assert list(result.columns) == registry.get(name).outputs
    assert result.iloc[-1].notna().all()


def test_vwap_restarts_each_week():
    idx = pd.DatetimeIndex(["2026-12-03", "2026-12-04", "2026-12-07", "2026-12-08"])  # Per, Cum | Pzt, Sal
    high = pd.Series([11.0, 13.0, 21.0, 23.0], idx)
    low = pd.Series([9.0, 11.0, 19.0, 21.0], idx)
    close = pd.Series([10.0, 12.0, 20.0, 22.0], idx)
    volume = pd.Series([100.0, 300.0, 200.0, 200.0], idx)
    result = vwap(high, low, close, volume, period=1)
    assert list(result) == pytest.approx([10.0, (10 * 100 + 12 * 300) / 400, 20.0, 21.0])
    # Dönem 2 (ay): hepsi Aralık, sıfırlanmaz
    assert vwap(high, low, close, volume, period=2).iloc[2] == pytest.approx((1000 + 3600 + 4000) / 600)


def test_vwap_on_hourly_bars_restarts_each_day():
    idx = pd.DatetimeIndex(["2026-12-07 10:00", "2026-12-07 11:00", "2026-12-08 10:00"])
    one = pd.Series([1.0, 3.0, 5.0], idx)
    result = vwap(one, one, one, pd.Series([1.0, 1.0, 1.0], idx), period=0)
    assert list(result) == pytest.approx([1.0, 2.0, 5.0])


def test_pivot_uses_the_previous_completed_week():
    # 1. hafta yarım (Per, Cum): ondan pivot yok. 2. hafta tam; 3. hafta 2. haftayı kullanır.
    idx = pd.DatetimeIndex(["2026-12-03", "2026-12-04", "2026-12-07", "2026-12-11", "2026-12-14", "2026-12-15"])
    high = pd.Series([12.0, 14.0, 30.0, 31.0, 40.0, 41.0], idx)
    low = pd.Series([8.0, 9.0, 25.0, 26.0, 35.0, 36.0], idx)
    close = pd.Series([10.0, 13.0, 28.0, 29.0, 38.0, 39.0], idx)
    result = pivot(high, low, close, period=1)
    assert result.iloc[:4].isna().all().all()
    p = (31 + 25 + 29) / 3
    assert result.iloc[4]["p"] == pytest.approx(p)
    assert result.iloc[4]["r1"] == pytest.approx(2 * p - 25)
    assert result.iloc[4]["s1"] == pytest.approx(2 * p - 31)
    assert result.iloc[4]["r2"] == pytest.approx(p + (31 - 25))
    assert result.iloc[4]["s2"] == pytest.approx(p - (31 - 25))
    assert result.iloc[5].equals(result.iloc[4])  # hafta içinde değişmez


def test_pivot_is_empty_after_a_week_without_bars():
    idx = pd.DatetimeIndex(["2026-11-30", "2026-12-07", "2026-12-21"])  # 14 Aralık haftası yok
    one = pd.Series([1.0, 2.0, 3.0], idx)
    result = pivot(one, one, one, period=1)
    assert result["p"].isna().all()  # 2. hafta: önceki yarım sayılır; 4. hafta: önceki hafta boş


def test_fractional_period_and_reversed_kama_are_rejected():
    prices = _prices(30)
    with pytest.raises(ValueError):
        registry.compute("vwap", prices, period=1.5)
    with pytest.raises(ValueError):
        kama(prices["close"], 10, 30, 2)


def test_historical_volatility_annualises_by_bar_size():
    returns = np.array([0.01, -0.01] * 15)
    close = pd.Series(100 * np.exp(np.cumsum(np.r_[0.0, returns])), index=pd.date_range("2024-01-05", periods=31,
                                                                                         freq="W-FRI"))
    expected = np.std(returns[-20:], ddof=1) * math.sqrt(52) * 100
    assert hist_vol(close, 20).iloc[-1] == pytest.approx(expected)


def test_period_must_be_between_zero_and_three():
    prices = _prices(30)
    with pytest.raises(ValueError):
        registry.compute("vwap", prices, period=4)


def test_bollinger_b_and_width():
    close = pd.Series([10.0, 11.0, 12.0, 13.0])
    std = np.std([11.0, 12.0, 13.0])
    upper, lower = 12 + 2 * std, 12 - 2 * std
    assert bollinger_b(close, 3, 2.0).iloc[-1] == pytest.approx((13 - lower) / (upper - lower))
    assert bollinger_width(close, 3, 2.0).iloc[-1] == pytest.approx(100 * (upper - lower) / 12)


def test_chandelier_long_stop_is_below_the_highest_high():
    prices = _prices()
    result = chandelier(prices["high"], prices["low"], prices["close"], 22, 3.0)
    assert list(result.columns) == ["long", "short"]
    highest = prices["high"].rolling(22).max()
    valid = result["long"].notna()
    assert (result["long"][valid] < highest[valid]).all()
    assert (result["short"][valid] > prices["low"].rolling(22).min()[valid]).all()


def test_squeeze_is_on_when_bands_are_narrow():
    calm = pd.Series(100 + 0.01 * np.sin(np.arange(60)))
    wild = pd.Series(100 + 5 * np.sign(np.sin(np.arange(60) * 1.7)))
    narrow = squeeze(calm + 1, calm - 1, calm)  # gün içi aralık geniş, kapanış sabit: bant kanalın içinde
    assert narrow["sikisma"].iloc[-1] == 1
    wide = squeeze(wild + 0.1, wild - 0.1, wild)
    assert wide["sikisma"].iloc[-1] == 0
    assert set(narrow["sikisma"].dropna().unique()) <= {0.0, 1.0}


def test_historical_volatility_is_annualised_percent():
    returns = np.array([0.01, -0.01] * 15)
    close = pd.Series(100 * np.exp(np.cumsum(np.r_[0.0, returns])))
    value = hist_vol(close, 20, 252).iloc[-1]
    expected = np.std(returns[-20:], ddof=1) * math.sqrt(252) * 100
    assert value == pytest.approx(expected)


def test_kama_follows_a_straight_line_and_stays_flat_in_noise():
    line = pd.Series(np.arange(1.0, 101.0))
    assert line.iloc[-1] - kama(line, 10, 2, 30).iloc[-1] < 2.0  # verimli trendde fiyata yakın
    zigzag = pd.Series([100.0, 101.0] * 50)
    k = kama(zigzag, 10, 2, 30)
    assert k.iloc[:9].isna().all()
    assert k.dropna().max() - k.dropna().min() < 1.0  # gürültüde yavaş


def test_zscore():
    close = pd.Series([1.0, 2.0, 3.0])
    assert zscore(close, 3).iloc[-1] == pytest.approx((3 - 2) / np.std([1, 2, 3]))


def test_linreg_channel_on_a_straight_line():
    line = pd.Series(np.arange(0.0, 50.0) * 2 + 5)
    result = linreg(line, 10, 2.0)
    assert result["mid"].iloc[-1] == pytest.approx(line.iloc[-1])
    assert result["upper"].iloc[-1] == pytest.approx(line.iloc[-1])  # artık sıfır: bant kapanır
    assert result["mid"].iloc[:9].isna().all()


def test_ad_line_accumulates_money_flow():
    high = pd.Series([12.0, 12.0])
    low = pd.Series([10.0, 10.0])
    close = pd.Series([12.0, 10.5])
    volume = pd.Series([100.0, 200.0])
    # 1. mum: kapanış en yüksekte → +100; 2. mum: ((10.5−10) − (12−10.5)) / 2 = −0.5 → −100
    assert list(ad_line(high, low, close, volume)) == pytest.approx([100.0, 0.0])


def test_new_indicators_work_in_formulas():
    prices = _prices()
    signal = evaluate(parse_formula("close > vwap(1) and zscore(20) < 2 and squeeze(column='sikisma') < 0.5"), prices)
    assert signal.dtype == bool and len(signal) == len(prices)
