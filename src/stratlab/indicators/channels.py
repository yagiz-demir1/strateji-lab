"""Donchian ve Keltner Kanalı göstergeleri (G-040, G-041)."""

import pandas as pd
from stratlab.indicators.moving_averages import ema
from stratlab.indicators.atr import atr


def donchian(high: pd.Series, low: pd.Series, window: int = 20) -> pd.DataFrame:
    """Donchian Kanalını hesaplar.

    upper = en yüksek high
    lower = en düşük low
    mid = (upper + lower) / 2
    """
    if window < 1:
        raise ValueError("window en az 1 olmalıdır.")

    upper = high.rolling(window=window).max()
    lower = low.rolling(window=window).min()
    mid = (upper + lower) / 2.0

    return pd.DataFrame({
        "upper": upper,
        "lower": lower,
        "mid": mid
    }, index=high.index)


def keltner(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 20, atr_window: int = 10, mult: float = 2.0) -> pd.DataFrame:
    """Keltner Kanalını hesaplar (G-041).

    mid = EMA(close, window)
    upper = mid + mult * ATR
    lower = mid - mult * ATR
    """
    if window < 1 or atr_window < 1:
        raise ValueError("window ve atr_window en az 1 olmalıdır.")

    mid = ema(close, window=window)
    k_atr = atr(high, low, close, window=atr_window)

    upper = mid + mult * k_atr
    lower = mid - mult * k_atr

    return pd.DataFrame({
        "mid": mid,
        "upper": upper,
        "lower": lower
    }, index=close.index)
