"""Atölye (Workshop) fonksiyonları: işlem listesi (G-070)."""

import numpy as np
import pandas as pd

COLUMNS = ["giris_tarihi", "giris_fiyati", "cikis_tarihi", "cikis_fiyati", "yon", "getiri", "gun"]


def trade_list(prices: pd.DataFrame, positions: pd.Series) -> pd.DataFrame:
    """Pozisyon serisinden işlem listesi üretir.

    Her işlem bir satırdır. Sütunlar: giris_tarihi, giris_fiyati, cikis_tarihi,
    cikis_fiyati, yon (uzun/kisa), getiri, gun.

    İşlem, pozisyonun 0'dan çıktığı günün kapanışında açılır; 0'a döndüğü
    ya da yön değiştirdiği günün kapanışında kapanır. Sonda açık kalan işlemin
    çıkışı boştur; getiri ve gün sayısı son kapanışa göredir.
    """
    if positions.empty:
        return pd.DataFrame(columns=COLUMNS)

    # Gün gün döngü yok (G-240): yön (işaret) değişen günler işlemin açıldığı ve kapandığı günlerdir.
    sign = np.sign(positions.fillna(0.0).to_numpy(dtype=float))
    previous = np.concatenate([[0.0], sign[:-1]])
    changed = sign != previous
    entries = np.flatnonzero(changed & (sign != 0))
    exits = np.flatnonzero(changed & (previous != 0))
    if not len(entries):
        return pd.DataFrame(columns=COLUMNS)

    close = prices["close"].to_numpy(dtype=float)
    last = len(sign) - 1
    closed = len(exits)  # açık kalan en fazla bir işlem vardır ve sondadır
    ends = np.concatenate([exits, np.full(len(entries) - closed, last)])
    entry_price = close[entries]
    ratio = close[ends] / entry_price
    long = sign[entries] > 0
    exit_dates = positions.index[ends].to_series(index=range(len(ends)))
    exit_price = close[ends].copy()
    exit_dates.iloc[closed:] = pd.NaT
    exit_price[closed:] = np.nan
    return pd.DataFrame({
        "giris_tarihi": positions.index[entries],
        "giris_fiyati": entry_price,
        "cikis_tarihi": exit_dates.to_numpy(),
        "cikis_fiyati": exit_price,
        "yon": np.where(long, "uzun", "kisa"),
        "getiri": np.where(long, ratio - 1.0, 1.0 - ratio),
        "gun": ends - entries,
    }, columns=COLUMNS)
