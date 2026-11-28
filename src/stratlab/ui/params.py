"""Strateji parametre tanımları, aralıkları, varsayılanları ve build_strategy fonksiyonu (G-038)."""

from collections.abc import Callable
import pandas as pd

from stratlab.strategies import STRATEGY_PARAMS, STRATEGIES
from stratlab.strategies.ma_crossover import ma_crossover_positions
from stratlab.strategies.rsi_reversion import rsi_reversion_positions
from stratlab.strategies.momentum import momentum_positions
from stratlab.strategies.bollinger_breakout import bollinger_breakout_positions
from stratlab.strategies.macd_strategy import macd_positions

PARAM_SPECS = {
    "ma_crossover": {
        "fast": {"type": "int", "min": 1, "max": 500, "step": 1, "default": 50},
        "slow": {"type": "int", "min": 1, "max": 1000, "step": 1, "default": 200},
        "ma_type": {"type": "select", "options": ["sma", "ema"], "default": "sma"},
    },
    "rsi_reversion": {
        "window": {"type": "int", "min": 2, "max": 200, "step": 1, "default": 14},
        "low": {"type": "float", "min": 0.0, "max": 100.0, "step": 1.0, "default": 30.0},
        "high": {"type": "float", "min": 0.0, "max": 100.0, "step": 1.0, "default": 70.0},
    },
    "momentum_12_1": {
        "lookback": {"type": "int", "min": 10, "max": 1000, "step": 1, "default": 252},
        "skip": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 21},
    },
    "bollinger_breakout": {
        "window": {"type": "int", "min": 2, "max": 200, "step": 1, "default": 20},
        "k": {"type": "float", "min": 0.1, "max": 5.0, "step": 0.1, "default": 2.0},
    },
    "macd": {
        "fast": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 12},
        "slow": {"type": "int", "min": 1, "max": 500, "step": 1, "default": 26},
        "signal": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 9},
    },
}


def build_strategy(name: str, params: dict | None = None) -> Callable[[pd.Series], pd.Series]:
    """Strateji adını ve parametrelerini alarak çalıştırılabilir fonksiyon döndürür.

    Verilmeyen parametreler PARAM_SPECS varsayılanlarından gelir. Değerler PARAM_SPECS sınırları içinde
    doğrulanır; dışındaysa ya da stratejiye özel koşul (ör. fast < slow) sağlanmazsa ValueError verir.
    """
    if name not in STRATEGY_PARAMS:
        raise ValueError(f"Bilinmeyen strateji: {name}")

    base_params = {k: v["default"] for k, v in PARAM_SPECS.get(name, {}).items()}
    merged_params = {**base_params, **(params or {})}

    specs = PARAM_SPECS.get(name, {})
    for p_name, p_val in merged_params.items():
        if p_name in specs:
            spec = specs[p_name]
            if spec["type"] == "int":
                val = int(p_val)
                if val < spec["min"] or val > spec["max"]:
                    raise ValueError(f"{p_name} değeri sınırlar dışında: {val}")
                merged_params[p_name] = val
            elif spec["type"] == "float":
                val = float(p_val)
                if val < spec["min"] or val > spec["max"]:
                    raise ValueError(f"{p_name} değeri sınırlar dışında: {val}")
                merged_params[p_name] = val
            elif spec["type"] == "select":
                if p_val not in spec["options"]:
                    raise ValueError(f"{p_name} değeri geçersiz: {p_val}")

    # Stratejiye özel kontroller
    if name == "ma_crossover":
        if merged_params["fast"] >= merged_params["slow"]:
            raise ValueError("fast periyodu slow periyodundan küçük olmalıdır.")
    elif name == "rsi_reversion":
        if merged_params["low"] >= merged_params["high"]:
            raise ValueError("low değeri high değerinden küçük olmalıdır.")
    elif name == "momentum_12_1":
        if merged_params["skip"] >= merged_params["lookback"]:
            raise ValueError("skip değeri lookback değerinden küçük olmalıdır.")
    elif name == "macd":
        if merged_params["fast"] >= merged_params["slow"]:
            raise ValueError("fast periyodu slow periyodundan küçük olmalıdır.")

    def strategy_func(close: pd.Series) -> pd.Series:
        if name == "ma_crossover":
            return ma_crossover_positions(close, **merged_params)
        elif name == "rsi_reversion":
            return rsi_reversion_positions(close, **merged_params)
        elif name == "momentum_12_1":
            return momentum_positions(close, **merged_params)
        elif name == "bollinger_breakout":
            return bollinger_breakout_positions(close, **merged_params)
        elif name == "macd":
            return macd_positions(close, **merged_params)
        else:
            return STRATEGIES[name](close)

    return strategy_func
