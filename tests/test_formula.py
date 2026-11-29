"""Formül dili ve dinamik gösterge hesaplama testleri (G-065)."""

import json

import numpy as np
import pandas as pd
import pytest

from stratlab.indicators import formula, registry
from stratlab.indicators.macd import macd
from stratlab.indicators.moving_averages import sma


@pytest.fixture
def prices():
    rng = np.random.default_rng(42)
    n = 100
    close = 100 + np.cumsum(rng.normal(0, 1, n))
    high = close + np.abs(rng.normal(0, 0.5, n))
    low = close - np.abs(rng.normal(0, 0.5, n))
    open_ = close + rng.normal(0, 0.2, n)
    volume = rng.integers(100, 1000, n).astype(float)
    idx = pd.bdate_range("2023-01-01", periods=n)
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close, "volume": volume}, index=idx)


def test_parse_valid_formula():
    parsed = formula.parse_formula("ema(close, 12) - ema(close, 26)")
    assert isinstance(parsed, formula.Formula)
    assert repr(parsed).startswith("Formula(")


def test_eval_series_functions_and_arithmetic(prices):
    res = formula.evaluate("sma(close, 20) + 5", prices)
    expected = sma(prices["close"], 20) + 5
    pd.testing.assert_series_equal(res, expected)


def test_eval_comparison_and_logic(prices):
    res = formula.evaluate("rsi(close, 14) < 30 and close > sma(close, 50)", prices)
    assert res.dtype == bool


def test_unsafe_formula_raises_value_error():
    with pytest.raises(ValueError):
        formula.parse_formula("__import__('os')")

    with pytest.raises(ValueError):
        formula.parse_formula("shift(close, -1)")

    with pytest.raises(ValueError):
        formula.parse_formula("close.rolling")


def test_eval_additional_series_functions(prices):
    close = prices["close"]
    res_stdev = formula.evaluate("stdev(close, 10)", prices)
    pd.testing.assert_series_equal(res_stdev, close.rolling(10).std())

    res_highest = formula.evaluate("highest(high, 10)", prices)
    pd.testing.assert_series_equal(res_highest, prices["high"].rolling(10).max())

    res_lowest = formula.evaluate("lowest(low, 10)", prices)
    pd.testing.assert_series_equal(res_lowest, prices["low"].rolling(10).min())

    res_abs = formula.evaluate("abs(close - open)", prices)
    pd.testing.assert_series_equal(res_abs, (close - prices["open"]).abs())

    res_log = formula.evaluate("log(close)", prices)
    pd.testing.assert_series_equal(res_log, np.log(close))


def test_json_formula_indicators(tmp_path):
    indicator_json = {
        "name": "test_fark_ind",
        "formula": "ema(close, 12) - ema(close, 26)",
        "display": "panel",
        "levels": [0],
    }
    file_path = tmp_path / "test_fark_ind.json"
    file_path.write_text(json.dumps(indicator_json), encoding="utf-8")

    loaded = formula.load_formula_indicators(tmp_path)
    assert "test_fark_ind" in loaded
    assert "test_fark_ind" in registry.names()
