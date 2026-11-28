"""Strateji parametre tanımları ve build_strategy fonksiyonu (G-038; tanımlar G-047 ile strategies/specs.py'de)."""

from collections.abc import Callable
import pandas as pd

from stratlab.strategies import STRATEGY_PARAMS, STRATEGIES
from stratlab.strategies.ma_crossover import ma_crossover_positions
from stratlab.strategies.rsi_reversion import rsi_reversion_positions
from stratlab.strategies.momentum import momentum_positions
from stratlab.strategies.bollinger_breakout import bollinger_breakout_positions
from stratlab.strategies.macd_strategy import macd_positions

from stratlab.strategies.specs import PARAM_SPECS  # G-047: tanımlar strategies/specs.py'de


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
