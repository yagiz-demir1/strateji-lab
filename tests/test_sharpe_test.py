"""Sharpe farkının anlamlılık testi (G-061) birim testleri."""

import math
import numpy as np
import pandas as pd
import pytest

from stratlab.validation.sharpe_test import sharpe_diff_test


def _generate_returns(seed: int, n: int = 1000, mean: float = 0.0003, sd: float = 0.01) -> pd.Series:
    """Test için sahte günlük getiri serisi üretir."""
    rng = np.random.default_rng(seed)
    return pd.Series(
        rng.normal(mean, sd, n),
        index=pd.bdate_range("2020-01-01", periods=n),
    )


def test_identical_series():
    """Aynı iki seri verildiğinde fark 0 ve p-değeri 1 olmalıdır."""
    r = _generate_returns(10)
    res = sharpe_diff_test(r, r.copy())
    assert res["diff"] == 0.0
    assert res["p_value"] == 1.0
    assert res["ci_low"] == 0.0
    assert res["ci_high"] == 0.0


def test_constant_edge_significance():
    """Belirgin getiri üstünlüğü olan seride p-değeri < 0.01 ve CI > 0 olmalıdır."""
    b = _generate_returns(20)
    a = b + 0.001
    res = sharpe_diff_test(a, b, n_boot=1000, seed=42)
    assert res["diff"] > 0
    assert res["p_value"] < 0.01
    assert res["ci_low"] > 0
    assert res["ci_low"] <= res["ci_high"]


def test_same_seed_reproducibility():
    """Aynı seed verildiğinde sonuçlar birebir aynı çıkmalıdır."""
    a = _generate_returns(30)
    b = _generate_returns(31)
    res1 = sharpe_diff_test(a, b, n_boot=200, seed=123)
    res2 = sharpe_diff_test(a, b, n_boot=200, seed=123)
    assert res1 == res2


def test_zero_variance_series():
    """Varyansı 0 olan seride diff NaN ve p-değeri 1 olmalıdır."""
    b = _generate_returns(40)
    a = pd.Series(0.0, index=b.index)
    res = sharpe_diff_test(a, b, n_boot=100)
    assert math.isnan(res["diff"])
    assert res["p_value"] == 1.0


@pytest.mark.parametrize("invalid_type", ["length", "dates", "short", "nan"])
def test_invalid_inputs(invalid_type):
    """Geçersiz girdilerin ValueError fırlattığı doğrulanır."""
    a = _generate_returns(50)
    b = _generate_returns(51)

    if invalid_type == "length":
        b = b.iloc[:-1]
    elif invalid_type == "dates":
        b = pd.Series(b.values, index=pd.bdate_range("2021-01-01", periods=len(b)))
    elif invalid_type == "short":
        a = a.iloc[:20]
        b = b.iloc[:20]
    elif invalid_type == "nan":
        a = a.copy()
        a.iloc[0] = np.nan

    with pytest.raises(ValueError):
        sharpe_diff_test(a, b)
