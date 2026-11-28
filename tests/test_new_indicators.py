"""Yeni göstergeler için otomatik testler (G-040).

Stokastik, Williams %R, Donchian Kanalı ve OBV (On-Balance Volume) göstergelerini
örnek verilerle test eder.
"""

import numpy as np
import pandas as pd
pytest = __import__("pytest")

from stratlab.indicators.oscillators import stochastic, williams_r
from stratlab.indicators.channels import donchian
from stratlab.indicators.volume import obv


def test_new_indicators_calculation():
    high = pd.Series([10.0, 12.0, 11.0, 14.0, 13.0, 15.0])
    low = pd.Series([8.0, 9.0, 9.0, 11.0, 10.0, 12.0])
    close = pd.Series([9.0, 11.0, 10.0, 13.0, 11.0, 14.0])
    volume = pd.Series([100.0, 200.0, 150.0, 300.0, 250.0, 400.0])

    # 1. Stokastik (%K, %D with window=3, d=3)
    stoch_df = stochastic(high, low, close, k=3, d=3)
    assert "k" in stoch_df.columns
    assert "d" in stoch_df.columns

    # Beklenen %K: [NaN, NaN, 50.0, 80.0, 40.0, 80.0]
    expected_k = [np.nan, np.nan, 50.0, 80.0, 40.0, 80.0]
    for val, exp in zip(stoch_df["k"], expected_k):
        if np.isnan(exp):
            assert np.isnan(val)
        else:
            assert pytest.approx(val, rel=1e-4) == exp

    # Beklenen %D (d=3): [NaN, NaN, NaN, NaN, 56.6667, 66.6667]
    expected_d = [np.nan, np.nan, np.nan, np.nan, 56.6667, 66.6667]
    for val, exp in zip(stoch_df["d"], expected_d):
        if np.isnan(exp):
            assert np.isnan(val)
        else:
            assert pytest.approx(val, rel=1e-4) == exp

    # 2. Williams %R (window=3)
    wr = williams_r(high, low, close, window=3)
    # Beklenen Williams %R: [NaN, NaN, -50.0, -20.0, -60.0, -20.0]
    expected_wr = [np.nan, np.nan, -50.0, -20.0, -60.0, -20.0]
    for val, exp in zip(wr, expected_wr):
        if np.isnan(exp):
            assert np.isnan(val)
        else:
            assert pytest.approx(val, rel=1e-4) == exp

    # 3. Donchian Kanalı (window=3)
    don_df = donchian(high, low, window=3)
    assert "upper" in don_df.columns
    assert "lower" in don_df.columns
    assert "mid" in don_df.columns

    # upper -> [NaN, NaN, 12.0, 14.0, 14.0, 15.0]
    # lower -> [NaN, NaN, 8.0, 9.0, 9.0, 10.0]
    # mid -> [NaN, NaN, 10.0, 11.5, 11.5, 12.5]
    expected_upper = [np.nan, np.nan, 12.0, 14.0, 14.0, 15.0]
    expected_lower = [np.nan, np.nan, 8.0, 9.0, 9.0, 10.0]
    expected_mid = [np.nan, np.nan, 10.0, 11.5, 11.5, 12.5]

    for val, exp in zip(don_df["upper"], expected_upper):
        if np.isnan(exp):
            assert np.isnan(val)
        else:
            assert pytest.approx(val, rel=1e-4) == exp

    for val, exp in zip(don_df["lower"], expected_lower):
        if np.isnan(exp):
            assert np.isnan(val)
        else:
            assert pytest.approx(val, rel=1e-4) == exp

    for val, exp in zip(don_df["mid"], expected_mid):
        if np.isnan(exp):
            assert np.isnan(val)
        else:
            assert pytest.approx(val, rel=1e-4) == exp

    # 4. OBV (On-Balance Volume)
    obv_series = obv(close, volume)
    # Beklenen OBV: [0, 200, 50, 350, 100, 500]
    expected_obv = [0.0, 200.0, 50.0, 350.0, 100.0, 500.0]
    for val, exp in zip(obv_series, expected_obv):
        assert pytest.approx(val, rel=1e-4) == exp


def test_zero_division_protection():
    high = pd.Series([10.0, 10.0, 10.0])
    low = pd.Series([10.0, 10.0, 10.0])
    close = pd.Series([10.0, 10.0, 10.0])

    stoch_df = stochastic(high, low, close, k=3, d=3)
    assert stoch_df["k"].isna().all()

    wr = williams_r(high, low, close, window=3)
    assert wr.isna().all()
