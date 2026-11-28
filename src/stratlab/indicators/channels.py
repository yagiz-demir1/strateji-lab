"""Donchian Kanalı göstergesi (G-040)."""

import pandas as pd


def donchian(high: pd.Series, low: pd.Series, window: int = 20) -> pd.DataFrame:
    """Donchian Kanalını hesaplar.

    upper = en yüksek high
    lower = en düşük low
    mid = (upper + lower) / 2
    """
    if window < 1:
        raise ValueError("window cannot be less than 1.")

    upper = high.rolling(window=window).max()
    lower = low.rolling(window=window).min()
    mid = (upper + lower) / 2.0

    return pd.DataFrame({
        "upper": upper,
        "lower": lower,
        "mid": mid
    }, index=high.index)
