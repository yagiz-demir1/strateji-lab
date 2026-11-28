"""Strateji kombinasyonları ve filtreleme testleri (G-048)."""

import pandas as pd
import pytest

from stratlab.strategies.combine import combine_positions, filter_positions
from stratlab.strategies.registry import get_strategy, register, StrategyDef
from stratlab.engine.backtest import run_backtest


def test_combine_average():
    """Ortalama kombinasyon yöntemini test eder."""
    p1 = pd.Series([1, 1, 0, 0])
    p2 = pd.Series([1, 0, 1, 0])
    p3 = pd.Series([1, 0, 0, 0])

    res = combine_positions([p1, p2, p3], method="average")
    expected = pd.Series([1.0, 1/3, 1/3, 0.0])
    pd.testing.assert_series_equal(res, expected)


def test_combine_weighted():
    """Ağırlıklı ortalama kombinasyon yöntemini test eder."""
    p1 = pd.Series([1, 1, 0, 0])
    p2 = pd.Series([1, 0, 1, 0])
    p3 = pd.Series([1, 0, 0, 0])

    res = combine_positions([p1, p2, p3], method="weighted", weights=[2.0, 1.0, 1.0])
    # (2*p1 + 1*p2 + 1*p3) / 4
    expected = pd.Series([1.0, 0.5, 0.25, 0.0])
    pd.testing.assert_series_equal(res, expected)


def test_combine_weights_error():
    """Negatif ağırlık durumunda ValueError fırlatır."""
    p1 = pd.Series([1, 0])
    with pytest.raises(ValueError):
        combine_positions([p1], method="weighted", weights=[-1.0])


def test_combine_vote():
    """Oylama (vote) kombinasyon yöntemini test eder."""
    p1 = pd.Series([1, 1, 0, 0])
    p2 = pd.Series([1, 0, 1, 0])
    p3 = pd.Series([1, 0, 0, 0])

    res = combine_positions([p1, p2, p3], method="vote")
    # Üç üyeden en az 2'si (> 1.5) 1 olmalı
    expected = pd.Series([1, 0, 0, 0])
    pd.testing.assert_series_equal(res, expected)


def test_combine_all():
    """Hepsi (all) kombinasyon yöntemini test eder."""
    p1 = pd.Series([1, 1, 0, 0])
    p2 = pd.Series([1, 0, 1, 0])
    p3 = pd.Series([1, 0, 0, 0])

    res = combine_positions([p1, p2, p3], method="all")
    expected = pd.Series([1, 0, 0, 0])
    pd.testing.assert_series_equal(res, expected)


def test_combine_any():
    """Herhangi biri (any) kombinasyon yöntemini test eder."""
    p1 = pd.Series([1, 1, 0, 0])
    p2 = pd.Series([1, 0, 1, 0])
    p3 = pd.Series([1, 0, 0, 0])

    res = combine_positions([p1, p2, p3], method="any")
    expected = pd.Series([1, 1, 1, 0])
    pd.testing.assert_series_equal(res, expected)


def test_filter_positions():
    """Filtreleme fonksiyonunu test eder."""
    base = pd.Series([1, 1, 1, 1])
    gate = pd.Series([1, 0, 1, 0])

    res = filter_positions(base, gate)
    expected = pd.Series([1, 0, 1, 0])
    pd.testing.assert_series_equal(res, expected)


def test_combination_registry_and_nested():
    """Kayıt sistemiyle kombinasyon ve iç içe kombinasyon çalışmasını test eder."""
    prices = pd.DataFrame({"close": [100, 102, 101, 105]}, index=pd.date_range("2024-01-01", periods=4))
    
    def dummy_pos(prices, val=1):
        return pd.Series([val]*len(prices), index=prices.index)
    
    register(StrategyDef("dummy1", dummy_pos, {}))
    
    strat_fn = get_strategy("kombinasyon")
    res = strat_fn(prices, method="average", members=[
        {"name": "dummy1", "params": {"val": 1}},
        {"name": "dummy1", "params": {"val": 0}}
    ])
    expected = pd.Series([0.5, 0.5, 0.5, 0.5])
    pd.testing.assert_series_equal(res, expected)


def test_combination_backtest_cost():
    """Kombinasyon sonucu oluşan kesirli pozisyonların maliyet hesaplamasını test eder."""
    close = pd.Series([100.0, 100.0, 100.0], index=pd.date_range("2024-01-01", periods=3))
    positions = pd.Series([0.0, 0.5, 0.5], index=close.index)
    bt = run_backtest(close, positions, cost_bps=10.0)
    assert not bt.empty
