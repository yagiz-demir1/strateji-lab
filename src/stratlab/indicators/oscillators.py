"""Stokastik, Williams %R ve CCI osilatör göstergeleri (G-040, G-041)."""

import numpy as np
import pandas as pd


def stochastic(high: pd.Series, low: pd.Series, close: pd.Series, k: int = 14, d: int = 3) -> pd.DataFrame:
    """Stokastik osilatör (%K ve %D) hesaplar.

    %K = (C - en düşük_low) / (en yüksek_high - en düşük_low) * 100
    %D = %K'nin d günlük basit hareketli ortalaması.
    En yüksek ile en düşük fiyat eşitse sıfıra bölme hatasını önlemek için değer NaN bırakılır.
    """
    if k < 1 or d < 1:
        raise ValueError("k ve d en az 1 olmalıdır.")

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
        raise ValueError("window en az 1 olmalıdır.")

    highest_high = high.rolling(window=window).max()
    lowest_low = low.rolling(window=window).min()

    denom = highest_high - lowest_low
    wr = pd.Series(np.nan, index=close.index)
    valid_mask = denom > 0
    wr[valid_mask] = ((highest_high[valid_mask] - close[valid_mask]) / denom[valid_mask]) * -100.0

    return wr


def cci(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 20) -> pd.Series:
    """Emtia Kanalı Endeksi (CCI) hesaplar (G-041).

    TP = (High + Low + Close) / 3
    CCI = (TP - TP_SMA) / (0.015 * Mean Absolute Deviation of TP)
    """
    if window < 1:
        raise ValueError("window en az 1 olmalıdır.")

    tp = (high + low + close) / 3.0
    tp_sma = tp.rolling(window=window).mean()

    mad = tp.rolling(window=window).apply(lambda x: np.mean(np.abs(x - np.mean(x))), raw=True)
    
    cci_series = pd.Series(np.nan, index=close.index)
    valid_mask = (mad > 0) & tp_sma.notna()
    cci_series[valid_mask] = (tp[valid_mask] - tp_sma[valid_mask]) / (0.015 * mad[valid_mask])

    return cci_series
