"""Yeni göstergeler için otomatik testler (G-040).

Stokastik, Williams %R, Donchian Kanalı ve OBV (On-Balance Volume) göstergelerini
elle hesaplanabilen örnek verilerle test eder (pencere 3).
"""

import numpy as np
import pandas as pd
import pytest

from stratlab.indicators.oscillators import stochastic, williams_r
from stratlab.indicators.channels import donchian
from stratlab.indicators.volume import obv

HIGH = pd.Series([10.0, 12.0, 11.0, 14.0, 13.0, 15.0])
LOW = pd.Series([8.0, 9.0, 9.0, 11.0, 10.0, 12.0])
CLOSE = pd.Series([9.0, 11.0, 10.0, 13.0, 11.0, 14.0])
VOLUME = pd.Series([100.0, 200.0, 150.0, 300.0, 250.0, 400.0])


def assert_values(series, expected):
    """NaN'ları da dikkate alarak seriyi beklenen listeyle karşılaştırır (±1e-4)."""
    assert len(series) == len(expected)
    for val, exp in zip(series, expected):
        if np.isnan(exp):
            assert np.isnan(val)
        else:
            assert val == pytest.approx(exp, abs=1e-4)


def test_stochastic_known_values():
    """Stokastik %K ve %D (k=3, d=3) elle hesaplanan değerlerle aynı."""
    stoch_df = stochastic(HIGH, LOW, CLOSE, k=3, d=3)
    assert list(stoch_df.columns) == ["k", "d"]
    assert_values(stoch_df["k"], [np.nan, np.nan, 50.0, 80.0, 40.0, 80.0])
    assert_values(stoch_df["d"], [np.nan, np.nan, np.nan, np.nan, 56.6667, 66.6667])


def test_williams_r_known_values():
    """Williams %R (pencere 3) elle hesaplanan değerlerle aynı."""
    assert_values(williams_r(HIGH, LOW, CLOSE, window=3), [np.nan, np.nan, -50.0, -20.0, -60.0, -20.0])


def test_donchian_known_values():
    """Donchian üst, alt ve orta çizgileri (pencere 3) elle hesaplanan değerlerle aynı."""
    don_df = donchian(HIGH, LOW, window=3)
    assert_values(don_df["upper"], [np.nan, np.nan, 12.0, 14.0, 14.0, 15.0])
    assert_values(don_df["lower"], [np.nan, np.nan, 8.0, 9.0, 9.0, 10.0])
    assert_values(don_df["mid"], [np.nan, np.nan, 10.0, 11.5, 11.5, 12.5])


def test_obv_known_values():
    """OBV: ilk gün 0; yükselişte hacim eklenir, düşüşte çıkarılır."""
    assert_values(obv(CLOSE, VOLUME), [0.0, 200.0, 50.0, 350.0, 100.0, 500.0])


def test_obv_unchanged_close_keeps_value():
    """Kapanış değişmediği gün OBV aynı kalır."""
    close = pd.Series([10.0, 11.0, 11.0, 10.0])
    volume = pd.Series([100.0, 200.0, 300.0, 50.0])
    assert_values(obv(close, volume), [0.0, 200.0, 200.0, 150.0])


def test_zero_division_protection():
    """En yüksek = en düşük olan pencerede %K ve %R NaN (sıfıra bölme yok)."""
    flat = pd.Series([10.0, 10.0, 10.0])
    assert stochastic(flat, flat, flat, k=3, d=3)["k"].isna().all()
    assert williams_r(flat, flat, flat, window=3).isna().all()
