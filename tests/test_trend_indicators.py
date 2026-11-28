"""Yeni göstergeler için birim testleri: CCI, Keltner, ADX, Ichimoku (G-041)."""

import numpy as np
import pandas as pd
import pytest

from stratlab.indicators.atr import atr
from stratlab.indicators.channels import keltner
from stratlab.indicators.moving_averages import ema
from stratlab.indicators.oscillators import cci
from stratlab.indicators.trend import adx, ichimoku


def test_cci_calculation():
    """CCI, görevdeki G-040 verisiyle (pencere 3) elle hesaplanan değerleri verir."""
    high = pd.Series([10.0, 12.0, 11.0, 14.0, 13.0, 15.0])
    low = pd.Series([8.0, 9.0, 9.0, 11.0, 10.0, 12.0])
    close = pd.Series([9.0, 11.0, 10.0, 13.0, 11.0, 14.0])
    res = cci(high, low, close, window=3)
    expected = [np.nan, np.nan, 12.5, 100.0, 0.0, 90.9091]
    for val, exp in zip(res.tolist(), expected):
        if np.isnan(exp):
            assert np.isnan(val)
        else:
            assert pytest.approx(val, abs=1e-4) == exp


def test_keltner_calculation():
    """Keltner kanalı hesaplama test fonksiyonu."""
    high = pd.Series([10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20], dtype=float)
    low = pd.Series([8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18], dtype=float)
    close = pd.Series([9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19], dtype=float)
    res = keltner(high, low, close, window=5, atr_window=3, mult=2.0)
    mid_exp = ema(close, window=5)
    atr_exp = atr(high, low, close, window=3)
    upper_exp = mid_exp + 2.0 * atr_exp
    lower_exp = mid_exp - 2.0 * atr_exp

    pd.testing.assert_series_equal(res["mid"], mid_exp, check_names=False)
    pd.testing.assert_series_equal(res["upper"], upper_exp, check_names=False)
    pd.testing.assert_series_equal(res["lower"], lower_exp, check_names=False)


def test_adx_calculation():
    """ADX ve DI hesaplama test fonksiyonu."""
    s = pd.Series(range(1, 61), dtype=float)
    high = s + 0.5
    low = s - 0.5
    close = s
    df = adx(high, low, close, window=14)

    assert "adx" in df.columns

    valid_adx = df["adx"].dropna()
    assert not valid_adx.empty
    assert (valid_adx >= 0).all() and (valid_adx <= 100).all()

    last_row = df.iloc[-1]
    assert last_row["adx"] > 25.0
    assert last_row["plus_di"] > last_row["minus_di"]


def test_adx_small_hand_calculated_example():
    """ADX (pencere 2) elle hesaplanan küçük örnek: ilk DI indeks 2'de, ilk ADX indeks 3'te (2 · pencere − 1).

    t=1..4 için TR = [1.5, 2.5, 2.5, 3], +DM = [1, 2, 0, 2], -DM = [0, 0, 1, 0].
    İndeks 2: S(TR)=2, S(+DM)=1.5, S(-DM)=0 → +DI 75, -DI 0, DX 100.
    İndeks 3: S(TR)=2.25, S(+DM)=0.75, S(-DM)=0.5 → +DI 33.33, -DI 22.22, DX 20 → ADX = (100 + 20) / 2 = 60.
    İndeks 4: S(TR)=2.625, S(+DM)=1.375, S(-DM)=0.25 → +DI 52.38, -DI 9.52, DX 69.23 → ADX = (60 + 69.23) / 2.
    """
    high = pd.Series([10.0, 11.0, 13.0, 12.0, 14.0])
    low = pd.Series([9.0, 10.0, 11.0, 10.0, 12.0])
    close = pd.Series([9.5, 10.5, 12.5, 11.0, 13.5])
    df = adx(high, low, close, window=2)
    nan = np.nan
    for column, expected in {
        "plus_di": [nan, nan, 75.0, 33.3333, 52.3810],
        "minus_di": [nan, nan, 0.0, 22.2222, 9.5238],
        "adx": [nan, nan, nan, 60.0, 64.6154],
    }.items():
        for val, exp in zip(df[column], expected):
            if np.isnan(exp):
                assert np.isnan(val)
            else:
                assert val == pytest.approx(exp, abs=1e-4)


def test_ichimoku_calculation():
    """Ichimoku Cloud hesaplama test fonksiyonu."""
    s = pd.Series(range(1, 70), dtype=float)
    high = s + 1.0
    low = s - 1.0
    close = s
    df = ichimoku(high, low, close)

    assert "tenkan" in df.columns
    assert "kijun" in df.columns
    assert "senkou_a" in df.columns
    assert "senkou_b" in df.columns

    expected_tenkan = (high.rolling(window=9).max() + low.rolling(window=9).min()) / 2.0
    expected_tenkan.name = "tenkan"
    pd.testing.assert_series_equal(df["tenkan"], expected_tenkan)
