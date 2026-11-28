"""Stokastik ve Williams %R osilatör göstergeleri (G-040)."""

import numpy as np
import pandas as pd


def stochastic(high: pd.Series, low: pd.Series, close: pd.Series, k: int = 14, d: int = 3) -> pd.DataFrame:
    """Stokastik osilatör (%K ve %D) hesaplar.

    %K = (C - en düşük_low) / (en yüksek_high - en düşük_low) * 100
    %D = %K'nin d günlük basit hareketli ortalaması.
    En yüksek ile en düşük fiyat eşitse sıfıra bölme hatasını önlemek için değer NaN bırakılır.
    """
    if k < 1 or d < 1:
        raise ValueError("k and d periods cannot be less than 1.")

    highest_high = high.rolling(window=k).max()
    lowest_low = low.rolling(window=k).min()

    denom = highest_high - lowest_low
    
    percent_k = pd.Series(np.nan, index=close.index)
    valid_mask = denom > 0
    percent_k[valid_mask] = ((close[valid_mask] - lowest_low[valid_mask]) / denom[valid_mask]) * 100.0

    percent_d = percent_k.rolling(window=d).mean()

    return pd.DataFrame({
        "k": percent_k,
        "d": percent_d
    }, index=close.index)


def williams_r(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 14) -> pd.Series:
    """Williams %R göstergesini hesaplar.

    Williams %R = (en yüksek - C) / (en yüksek - en düşük) * -100
    """
    if window < 1:
        raise ValueError("window cannot be less than 1.")

    highest_high = high.rolling(window=window).max()
    lowest_low = low.rolling(window=window).min()

    denom = highest_high - lowest_low
    wr = pd.Series(np.nan, index=close.index)
    valid_mask = denom > 0
    wr[valid_mask] = ((highest_high[valid_mask] - close[valid_mask]) / denom[valid_mask]) * -100.0

    return wr
