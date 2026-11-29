"""RSI (Göreceli Güç Endeksi) gösterge hesaplama fonksiyonu (G-022)."""

import numpy as np
import pandas as pd


def rsi(series: pd.Series, window: int = 14) -> pd.Series:
    """Wilder yöntemiyle Göreceli Güç Endeksi (RSI) hesaplar.

    İlk ortalama kazanç ve kayıp, ilk 'window' değişimin basit ortalamasıdır.
    Sonraki değerler: (önceki * (window - 1) + mevcut) / window
    """
    if window < 2:
        raise ValueError("window değeri 2'den küçük olamaz.")

    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)

    avg_gain = np.full(len(series), np.nan)
    avg_loss = np.full(len(series), np.nan)
    if len(series) <= window:
        return pd.Series(avg_gain, index=series.index)

    # İlk ortalama: fiyat 0…window arasındaki window adet değişimin ortalaması; window. indekse yazılır.
    curr_avg_gain = gain.iloc[1 : window + 1].mean()
    curr_avg_loss = loss.iloc[1 : window + 1].mean()
    avg_gain[window] = curr_avg_gain
    avg_loss[window] = curr_avg_loss

    # Wilder düzeltmesi; değerler Python listesinden okunur (iloc'tan çok daha hızlı, aynı sonuç).
    gains = gain.tolist()
    losses = loss.tolist()
    for i in range(window + 1, len(series)):
        curr_avg_gain = (curr_avg_gain * (window - 1) + gains[i]) / window
        curr_avg_loss = (curr_avg_loss * (window - 1) + losses[i]) / window
        avg_gain[i] = curr_avg_gain
        avg_loss[i] = curr_avg_loss

    # Kayıp yoksa ve kazanç varsa RSI 100; hiç hareket yoksa (ikisi de 0) NaN.
    with np.errstate(divide="ignore", invalid="ignore"):
        rsi_values = 100.0 - (100.0 / (1.0 + avg_gain / avg_loss))
    no_loss = avg_loss == 0
    rsi_values[no_loss] = np.where(avg_gain[no_loss] > 0, 100.0, np.nan)
    rsi_values[:window] = np.nan
    return pd.Series(rsi_values, index=series.index)
