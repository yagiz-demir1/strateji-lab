"""Geleceğe bakma (look-ahead) testi: hiçbir strateji ve gösterge t gününden sonraki veriyi kullanmaz.

Yöntem: veriyi t gününde kesip hesaplanan sonuç, bütün veriyle hesaplanan sonucun ilk t günüyle bit bit
aynı olmalı. Bir hesap sonraki günlere bakıyorsa (ör. shift(-1), center=True, bütün serinin ortalaması,
bfill) kesilmiş veride farklı sonuç verir ve bu test başarısız olur.

Kayıt sistemindeki her strateji (eklentiler dahil) otomatik olarak teste girer. Varsayılan
parametreyle çalışamayan yeni bir strateji eklenirse EXAMPLE_ARGS'a örnek parametre eklenmelidir.
(Claude, 2026-11-29)
"""

import numpy as np
import pandas as pd
import pytest

import stratlab.strategies  # noqa: F401  (yerleşik stratejiler kayıt sistemine eklenir)
from stratlab.indicators.atr import atr
from stratlab.indicators.bollinger import bollinger
from stratlab.indicators.channels import donchian, keltner
from stratlab.indicators.macd import macd
from stratlab.indicators.moving_averages import ema, sma
from stratlab.indicators.oscillators import cci, stochastic, williams_r
from stratlab.indicators.rsi import rsi
from stratlab.indicators.trend import adx, ichimoku
from stratlab.indicators.volume import obv
from stratlab.strategies import registry
from stratlab.strategies.rules import INDICATOR_NAMES, IndicatorSpec, indicator_series

registry.load_plugins()

N_DAYS = 700
CUTS = [260, 333, 480, 699]

# Varsayılan parametreyle çalışamayan stratejiler için örnek parametreler.
EXAMPLE_ARGS = {
    "kural": {
        "entry": {"left": {"name": "rsi", "params": {"window": 14}}, "op": "<", "right": 35},
        "exit": {"left": {"name": "close"}, "op": "crosses_above", "right": {"name": "sma", "params": {"window": 20}}},
    },
    "kombinasyon": {
        "method": "vote",
        "members": [{"name": "macd"}, {"name": "rsi_reversion"}, {"name": "bollinger_breakout"}],
        "gate": {"name": "ma_crossover", "params": {"fast": 20, "slow": 60}},
    },
}


@pytest.fixture(scope="module")
def prices() -> pd.DataFrame:
    rng = np.random.default_rng(2026)
    idx = pd.bdate_range("2020-01-01", periods=N_DAYS)
    close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.02, N_DAYS)))
    spread = np.abs(rng.normal(0, 0.01, N_DAYS)) * close
    open_ = close * (1 + rng.normal(0, 0.005, N_DAYS))
    high = np.maximum(close, open_) + spread
    low = np.minimum(close, open_) - spread
    volume = rng.integers(1_000, 100_000, N_DAYS).astype(float)
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close, "volume": volume}, index=idx)


def _assert_causal(compute, prices: pd.DataFrame):
    full = compute(prices)
    for cut in CUTS:
        part = compute(prices.iloc[:cut])
        expected = full.iloc[:cut]
        if isinstance(full, pd.DataFrame):
            pd.testing.assert_frame_equal(part, expected, check_exact=True, check_freq=False)
        else:
            pd.testing.assert_series_equal(part, expected, check_exact=True, check_freq=False)


@pytest.mark.parametrize("name", registry.names())
def test_registered_strategy_does_not_look_ahead(name, prices):
    func = registry.get(name).func
    args = EXAMPLE_ARGS.get(name, {})
    try:
        func(prices, **args)
    except TypeError as exc:  # zorunlu parametre eksik
        pytest.fail(f"'{name}' varsayılan parametreyle çalışmıyor; EXAMPLE_ARGS'a örnek ekleyin ({exc})")
    _assert_causal(lambda df: func(df, **args), prices)


@pytest.mark.parametrize("name", INDICATOR_NAMES)
def test_rule_builder_indicator_does_not_look_ahead(name, prices):
    columns = {"macd": ["macd", "signal", "hist"], "stochastic": ["k", "d"], "adx": ["adx", "plus_di", "minus_di"]}
    params = {} if name in ("close", "macd", "stochastic") else {"window": 10}
    for column in columns.get(name, [None]):
        spec = IndicatorSpec(name, params, column)
        _assert_causal(lambda df, spec=spec: indicator_series(df, spec), prices)


INDICATORS = {
    "sma": lambda df: sma(df["close"], 20),
    "ema": lambda df: ema(df["close"], 20),
    "rsi": lambda df: rsi(df["close"], 14),
    "macd": lambda df: macd(df["close"]),
    "bollinger": lambda df: bollinger(df["close"]),
    "atr": lambda df: atr(df["high"], df["low"], df["close"]),
    "donchian": lambda df: donchian(df["high"], df["low"]),
    "keltner": lambda df: keltner(df["high"], df["low"], df["close"]),
    "stochastic": lambda df: stochastic(df["high"], df["low"], df["close"]),
    "williams_r": lambda df: williams_r(df["high"], df["low"], df["close"]),
    "cci": lambda df: cci(df["high"], df["low"], df["close"]),
    "adx": lambda df: adx(df["high"], df["low"], df["close"]),
    "ichimoku": lambda df: ichimoku(df["high"], df["low"], df["close"]),
    "obv": lambda df: obv(df["close"], df["volume"]),
}


@pytest.mark.parametrize("name", sorted(INDICATORS))
def test_indicator_does_not_look_ahead(name, prices):
    _assert_causal(INDICATORS[name], prices)


def test_lookahead_is_detected(prices):
    """Testin kendisi çalışıyor mu: yarının kapanışına bakan sahte strateji yakalanmalı."""
    def cheating(df):
        return (df["close"].shift(-1) > df["close"]).astype(int)

    with pytest.raises(AssertionError):
        _assert_causal(cheating, prices)
