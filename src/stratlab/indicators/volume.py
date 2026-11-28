"""OBV (On-Balance Volume) göstergesi (G-040)."""

import numpy as np
import pandas as pd


def obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    """On-Balance Volume (OBV) göstergesini hesaplar.

    İlk gün 0'dan başlar. Kapanış yükselirse hacim eklenir, düşerse çıkarılır, aynıysa değişmez.
    """
    if len(close) != len(volume):
        raise ValueError("close ve volume serileri aynı uzunlukta olmalıdır.")

    if close.empty:
        return pd.Series(dtype=float)

    diff = close.diff()
    direction = np.sign(diff)
    direction.iloc[0] = 0.0
    direction = direction.fillna(0.0)

    signed_volume = direction * volume
    obv_series = signed_volume.cumsum()
    return obv_series
