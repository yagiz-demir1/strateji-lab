"""Strateji parametre tanımları, aralıkları, varsayılanları ve build_strategy fonksiyonu (G-038)."""

from collections.abc import Callable
import pandas as pd

from stratlab.strategies.registry import get, names
from stratlab.strategies.ma_crossover import ma_crossover_positions
from stratlab.strategies.rsi_reversion import rsi_reversion_positions
from stratlab.strategies.momentum import momentum_positions
from stratlab.strategies.bollinger_breakout import bollinger_breakout_positions
from stratlab.strategies.macd_strategy import macd_positions

PARAM_SPECS = {
    name: get(name).param_specs
    for name in names()
    if name != "kural"
}


def build_strategy(name: str, params: dict | None = None) -> Callable[[pd.Series], pd.Series]:
    """Strateji adını ve parametrelerini alarak çalıştırılabilir fonksiyon döndürür.

    Verilmeyen parametreler PARAM_SPECS varsayılanlarından gelir. Değerler PARAM_SPECS sınırları içinde
    doğrulanır; dışındaysa ya da stratejiye özel koşul (ör. fast < slow) sağlanmazsa ValueError verir.
    """
    if name not in names():
        raise ValueError(f"Bilinmeyen strateji: {name}")

    specs = PARAM_SPECS.get(name, {})
    base_params = {k: v["default"] for k, v in specs.items()}
    merged_params = {**base_params, **(params or {})}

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
        if merged_params["fast"] >= merged_params[
            "slow"
        ]:
            raise ValueError("fast periyodu slow periyodundan küçük olmalıdır.")

    defn = get(name)

    def strategy_func(close: pd.Series) -> pd.Series:
        prices_df = pd.DataFrame({"close": close})
        return defn.func(prices_df, **merged_params)

    return strategy_func
