'''Hareketli ortalama kesisimi stratejisi hesaplama fonksiyonlari.'''

import pandas as pd
from stratlab.indicators.moving_averages import sma, ema


def ma_crossover_positions(close: pd.Series, fast: int, slow: int, ma_type: str = "sma") -> pd.Series:
    '''Kisa ve uzun vadeli hareketli ortalama kesisimine gore pozisyon serisi (0 veya 1) uretir.

    ma_type "sma" veya "ema" olabilir. Kisa ortalama uzun ortalamanin ustundeyse pozisyon 1, aksi halde 0 olur.
    '''
    if fast >= slow:
        raise ValueError("fast periyodu slow periyodundan kucuk olmalidir.")
    if fast < 1 or slow < 1:
        raise ValueError("Periyotlar en az 1 olmalidir.")

    if ma_type.lower() == "sma":
        fast_ma = sma(close, window=fast)
        slow_ma = sma(close, window=slow)
    elif ma_type.lower() == "ema":
        fast_ma = ema(close, window=fast)
        slow_ma = ema(close, window=slow)
    else:
        raise ValueError(f"Bilinmeyen hareketli ortalama turu: {ma_type}")

    positions = (fast_ma > slow_ma).astype(int)
    return positions
