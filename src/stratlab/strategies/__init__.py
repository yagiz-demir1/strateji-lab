"""Stratejiler modülü."""

from stratlab.strategies.ma_crossover import ma_crossover_positions
from stratlab.strategies.rsi_reversion import (
    threshold_positions,
    rsi_reversion_positions,
)
from stratlab.strategies.momentum import momentum_positions
from stratlab.strategies.bollinger_breakout import bollinger_breakout_positions
from stratlab.strategies.macd_strategy import macd_positions
from stratlab.strategies.registry import get, names, load_plugins, StrategyDef, register

# G-047: STRATEGY_PARAMS ve STRATEGIES kayıt sisteminden beslenir
STRATEGY_PARAMS = {
    name: {k: v["default"] for k, v in get(name).param_specs.items()}
    for name in names()
    if name != "kural"
}

STRATEGIES = {
    name: (lambda defn=get(name): lambda close: defn.func(pd.DataFrame({"close": close})))()
    for name in names()
    if name != "kural"
}

# backward compatibility wrappers
def _wrapped_ma_crossover(close):
    return STRATEGIES["ma_crossover"](close)

def _wrapped_rsi_reversion(close):
    return STRATEGIES["rsi_reversion"](close)

def _wrapped_momentum(close):
    return STRATEGIES["momentum_12_1"](close)

def _wrapped_bollinger(close):
    return STRATEGIES["bollinger_breakout"](close)

def _wrapped_macd(close):
    return STRATEGIES["macd"](close)

__all__ = [
    "ma_crossover_positions",
    "threshold_positions",
    "rsi_reversion_positions",
    "momentum_positions",
    "bollinger_breakout_positions",
    "macd_positions",
    "STRATEGIES",
    "STRATEGY_PARAMS",
]
