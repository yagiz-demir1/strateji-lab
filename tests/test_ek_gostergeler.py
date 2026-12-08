"""08.12 (Yağız): göstergeler menüsüne eklenen yeni göstergeler.

Her gösterge elle hesaplanabilen küçük örnekle denetlenir; hepsi kayıt sisteminde olmalı. Geleceğe bakmama testi
(test_no_lookahead.py) kayıttaki her göstergeyi kendiliğinden kapsar.
"""

import numpy as np
import pandas as pd
import pytest

from vela.indicators import registry
from vela.indicators.extra import (
    aroon, awesome, cmf, dema, hma, mfi, momentum, psar, roc, stddev, stoch_rsi, supertrend, tema, vwma, wma,
)

CLOSE = pd.Series([10.0, 11.0, 12.0, 11.0, 13.0, 14.0])
HIGH = pd.Series([10.5, 11.5, 12.5, 12.0, 13.5, 14.5])
LOW = pd.Series([9.5, 10.5, 11.0, 10.5, 12.0, 13.0])
VOLUME = pd.Series([100.0, 200.0, 100.0, 300.0, 100.0, 200.0])

NEW = {"wma", "hma", "dema", "tema", "vwma", "psar", "supertrend", "mfi", "roc", "momentum", "cmf", "stoch_rsi",
       "aroon", "awesome", "stddev"}


def approx(series, expected):
    assert len(series) == len(expected)
    for value, want in zip(series, expected):
        if want is None:
            assert np.isnan(value)
        else:
            assert value == pytest.approx(want, abs=1e-6)


def test_new_indicators_are_registered_with_titles():
    names = set(registry.names())
    assert NEW <= names
    for name in NEW:
        definition = registry.get(name)
        assert definition.title and definition.display in ("fiyat", "panel") and definition.outputs


def test_wma_weights_recent_prices_more():
    # pencere 3: (1·a + 2·b + 3·c) / 6
    approx(wma(CLOSE, 3), [None, None, (10 + 22 + 36) / 6, (11 + 24 + 33) / 6, (12 + 22 + 39) / 6,
                           (11 + 26 + 42) / 6])


def test_roc_and_momentum():
    approx(roc(CLOSE, 2), [None, None, 20.0, 0.0, 100 * (13 / 12 - 1), 100 * (14 / 11 - 1)])
    approx(momentum(CLOSE, 2), [None, None, 2.0, 0.0, 1.0, 3.0])


def test_vwma_is_volume_weighted():
    expected = (11 * 200 + 12 * 100) / 300
    assert vwma(CLOSE, VOLUME, 2).iloc[2] == pytest.approx(expected)


def test_stddev_is_population_deviation():
    assert stddev(CLOSE, 3).iloc[2] == pytest.approx(np.std([10, 11, 12]))


def test_dema_and_tema_follow_a_straight_line_without_lag():
    line = pd.Series(np.arange(1.0, 201.0))
    assert dema(line, 10).iloc[-1] == pytest.approx(200.0, abs=0.01)
    assert tema(line, 10).iloc[-1] == pytest.approx(200.0, abs=0.01)
    assert hma(line, 16).iloc[-1] == pytest.approx(200 - 2 / 3)  # Hull: gecikme 2/3 mum (WMA(16)·15/3 yerine)


def test_cmf_and_mfi_bounds():
    value = cmf(HIGH, LOW, CLOSE, VOLUME, 3).iloc[-1]
    assert -1 <= value <= 1
    flow = mfi(HIGH, LOW, CLOSE, VOLUME, 3)
    assert flow.iloc[:3].isna().all()
    assert ((flow.dropna() >= 0) & (flow.dropna() <= 100)).all()
    # Sadece yükselen tipik fiyat: MFI 100
    up = pd.Series(np.arange(1.0, 11.0))
    assert mfi(up + 0.5, up - 0.5, up, pd.Series(np.ones(10)), 3).iloc[-1] == pytest.approx(100.0)


def test_aroon_counts_bars_since_extremes():
    result = aroon(HIGH, LOW, 3)
    # Son 4 mumda en yüksek son mumda (0 mum önce): yukarı 100; en düşük 2 mum önce: aşağı 100·(3−2)/3.
    assert result["aroon_up"].iloc[-1] == pytest.approx(100.0)
    assert result["aroon_down"].iloc[-1] == pytest.approx(100 / 3)
    assert result["aroon_up"].iloc[:3].isna().all()


def test_awesome_oscillator_is_histogram():
    prices = pd.DataFrame({"high": np.arange(2.0, 52.0), "low": np.arange(0.0, 50.0)})
    result = awesome(prices["high"], prices["low"])
    median = (prices["high"] + prices["low"]) / 2
    assert result.iloc[-1] == pytest.approx(median.tail(5).mean() - median.tail(34).mean())
    assert registry.get("awesome").outputs == ["hist"]


def test_stoch_rsi_is_between_zero_and_hundred():
    rng = np.random.default_rng(1)
    close = pd.Series(100 + rng.normal(0, 1, 200).cumsum())
    result = stoch_rsi(close)
    assert list(result.columns) == ["k", "d"]
    values = result.dropna()
    assert len(values) > 100 and ((values >= 0) & (values <= 100)).all().all()


def test_psar_flips_below_price_in_an_uptrend_and_above_in_a_downtrend():
    up = pd.Series(np.arange(10.0, 40.0))
    sar = psar(up + 0.5, up - 0.5)
    assert (sar.iloc[5:] < up.iloc[5:] - 0.5).all()
    down = pd.Series(np.arange(40.0, 10.0, -1))
    sar = psar(down + 0.5, down - 0.5)
    assert (sar.iloc[5:] > down.iloc[5:] + 0.5).all()


def test_supertrend_sits_below_rising_and_above_falling_prices():
    up = pd.Series(np.arange(10.0, 60.0))
    line = supertrend(up + 0.5, up - 0.5, up, window=10, mult=3.0)
    assert (line.dropna() < up[line.notna()]).all()
    down = pd.Series(np.arange(60.0, 10.0, -1))
    line = supertrend(down + 0.5, down - 0.5, down, window=10, mult=3.0)
    assert (line.dropna().iloc[5:] > down[line.notna()].iloc[5:]).all()


@pytest.mark.parametrize("name", sorted(NEW))
def test_registry_computes_each_new_indicator(name):
    rng = np.random.default_rng(7)
    close = 100 + rng.normal(0, 1, 300).cumsum()
    prices = pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close,
                           "volume": rng.integers(1000, 5000, 300).astype(float)},
                          index=pd.bdate_range("2024-01-01", periods=300))
    result = registry.compute(name, prices)
    assert list(result.columns) == registry.get(name).outputs
    assert result.iloc[-1].notna().all()
