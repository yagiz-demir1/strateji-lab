"""Atölye (Workshop) fonksiyonları: işlem listesi (G-070)."""


import pandas as pd
import numpy as np


def trade_list(prices: pd.DataFrame, positions: pd.Series) -> pd.DataFrame:
    """Pozisyon serisinden işlem listesi üretir.

    Her işlem bir satırdır. Sütunlar: giris_tarihi, giris_fiyati, cikis_tarihi,
    cikis_fiyati, yon (uzun/kisa), getiri, gun.

    İşlem, pozisyonun 0'dan çıktığı günün kapanışında açılır; 0'a döndüğü
    ya da yön değiştirdiği günün kapanışında kapanır.
    """
    if positions.empty:
        return pd.DataFrame(columns=["giris_tarihi", "giris_fiyati", "cikis_tarihi", "cikis_fiyati", "yon", "getiri", "gun"])

    close = prices["close"]
    trades = []
    active_trade = None
    
    # Pozisyon değerleri: NaN -> 0.0
    pos = positions.fillna(0.0).astype(float)
    
    for i in range(len(pos)):
        current_pos = pos.iloc[i]
        prev_pos = pos.iloc[i-1] if i > 0 else 0.0
        
        # İşlem kapama veya yön değişimi (1 -> -1 gibi)
        if active_trade is not None:
            # Kapama koşulu: pozisyonun 0 olması veya yönün (işaretin) değişmesi
            if current_pos == 0 or np.sign(current_pos) != np.sign(prev_pos):
                active_trade["cikis_tarihi"] = pos.index[i]
                active_trade["cikis_fiyati"] = float(close.iloc[i])
                
                entry_px = active_trade["giris_fiyati"]
                exit_px = active_trade["cikis_fiyati"]
                
                if active_trade["yon"] == "uzun":
                    active_trade["getiri"] = exit_px / entry_px - 1.0
                else:
                    active_trade["getiri"] = 1.0 - exit_px / entry_px
                
                # İşlem günü sayısı (indeksler arasındaki fark)
                entry_idx = pos.index.get_loc(active_trade["giris_tarihi"])
                active_trade["gun"] = i - entry_idx
                
                trades.append(active_trade)
                active_trade = None

        # İşlem açma (0'dan çıkış veya yön değişimi)
        if current_pos != 0 and active_trade is None:
            active_trade = {
                "giris_tarihi": pos.index[i],
                "giris_fiyati": float(close.iloc[i]),
                "cikis_tarihi": pd.NaT,
                "cikis_fiyati": np.nan,
                "yon": "uzun" if current_pos > 0 else "kisa",
                "getiri": 0.0,
                "gun": 0
            }

    # Açık kalan işlem varsa ekle
    if active_trade is not None:
        # Bitme şartı: "getiri ve gun son kapanışla"
        entry_idx = pos.index.get_loc(active_trade["giris_tarihi"])
        last_idx = len(pos) - 1
        active_trade["gun"] = last_idx - entry_idx
        
        entry_px = active_trade["giris_fiyati"]
        last_px = float(close.iloc[last_idx])
        if active_trade["yon"] == "uzun":
            active_trade["getiri"] = last_px / entry_px - 1.0
        else:
            active_trade["getiri"] = 1.0 - last_px / entry_px
            
        trades.append(active_trade)

    df = pd.DataFrame(trades)
    if df.empty:
        return pd.DataFrame(columns=["giris_tarihi", "giris_fiyati", "cikis_tarihi", "cikis_fiyati", "yon", "getiri", "gun"])
        
    return df[["giris_tarihi", "giris_fiyati", "cikis_tarihi", "cikis_fiyati", "yon", "getiri", "gun"]]
