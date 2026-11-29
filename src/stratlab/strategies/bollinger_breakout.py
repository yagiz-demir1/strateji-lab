"""Bollinger kırılım stratejisi (G-015).

Fiyat üst bandı aşınca alım (1), orta bandın altına inince satış (0) mantığını uygular.
"""

import numpy as np
import pandas as pd
from stratlab.indicators.bollinger import bollinger


def bollinger_breakout_positions(close: pd.Series, window: int = 20, k: float = 2.0) -> pd.Series:
    """Bollinger bant kırılımı stratejisine göre pozisyon serisi (0 veya 1) üretir.

    Fiyat üst bandın üstüne çıktığında (close > upper) pozisyon 1 olur.
    Fiyat orta bandın altına indiğinde (close < mid) pozisyon 0 olur.
    Arada önceki pozisyon korunur. Bantların hesaplanamadığı ilk günlerde pozisyon 0'dır.
    """
    bands = bollinger(close, window=window, k=k)
    c = close.to_numpy(dtype=float)
    u = bands["upper"].to_numpy(dtype=float)
    m = bands["mid"].to_numpy(dtype=float)
    # Olay günleri: orta bant altı → 0, üst bant üstü → 1 (öncelikli), bant yok → 0; diğer günler korunur.
    events = np.full(len(c), np.nan)
    events[c < m] = 0
    events[c > u] = 1
    events[np.isnan(u) | np.isnan(m)] = 0
    positions = pd.Series(events).ffill().fillna(0).astype(int).to_numpy()
    return pd.Series(positions, index=close.index, dtype=int)
