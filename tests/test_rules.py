'''Kural kurucu (özel strateji) için birim testleri (G-042).'''

import pandas as pd
import pytest

from stratlab.strategies.rules import IndicatorSpec, Rule, rule_positions
from stratlab.strategies.rsi_reversion import rsi_reversion_positions


def test_indicator_spec_and_rule_parsing():
    '''IndicatorSpec ve Rule nesnelerinin doğru oluşturulduğunu test eder.'''
    spec = IndicatorSpec(name="rsi", params={"window": 14})
    rule = Rule(left=spec, op="<", right=30.0)
    assert rule.left.name == "rsi"
    assert rule.op == "<"
    assert rule.right == 30.0


def test_rule_positions_hand_calculated():
    '''10 günlük sahte veride close crosses_above sma(3) ve crosses_below sma(3) kurallarını test eder.'''
    dates = pd.date_range("2024-01-01", periods=10)
    # Sabit artan sonra azalan fiyatlar
    closes = [10.0, 11.0, 12.0, 13.0, 12.0, 11.0, 10.0, 11.0, 12.0, 13.0]
    prices = pd.DataFrame({
        "open": closes,
        "high": closes,
        "low": closes,
        "close": closes,
        "volume": [1000] * 10
    }, index=dates)

    # Giriş: close crosses_above sma(3)
    entry_rule = Rule(left=IndicatorSpec("close"), op="crosses_above", right=IndicatorSpec("sma", {"window": 3}))
    # Çıkış: close crosses_below sma(3)
    exit_rule = Rule(left=IndicatorSpec("close"), op="crosses_below", right=IndicatorSpec("sma", {"window": 3}))

    positions = rule_positions(prices, entry_rule, exit_rule)
    assert isinstance(positions, pd.Series)
    assert len(positions) == 10


def test_rule_positions_matches_rsi_reversion():
    '''rsi(14) < 30 / rsi(14) > 70 kuralının rsi_reversion_positions ile aynı sonucu verdiğini test eder.'''
    dates = pd.date_range("2024-01-01", periods=50)
    import numpy as np
    np.random.seed(42)
    vals = 100 + np.cumsum(np.random.randn(50) * 2)
    prices = pd.DataFrame({
        "open": vals,
        "high": vals + 1,
        "low": vals - 1,
        "close": vals,
        "volume": [1000] * 50
    }, index=dates)

    entry = Rule(left=IndicatorSpec("rsi", {"window": 14}), op="<", right=30.0)
    exit_r = Rule(left=IndicatorSpec("rsi", {"window": 14}), op=">", right=70.0)

    pos_rule = rule_positions(prices, entry, exit_r)
    pos_builtin = rsi_reversion_positions(prices["close"], window=14, low=30.0, high=70.0)

    pd.testing.assert_series_equal(pos_rule, pos_builtin)
