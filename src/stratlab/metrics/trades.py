"""İşlem sayısı ve isabet oranı metrikleri (G-017, G-044)."""

import numpy as np
import pandas as pd


def trade_count(positions: pd.Series) -> int:
    """Stratejinin yaptığı toplam işlem sayısını hesaplar.

    Aynı işaretli (pozitif veya negatif) kesintisiz pozisyon dizisi tek bir işlemdir.
    İşaret değişimi (örn. -1'den 0.5'e) eski işlemin bitip yenisinin başladığını gösterir.
    Büyüklük değişimi (0.5 -> 1) yeni işlem sayılmaz.
    """
    if positions.empty:
        return 0

    count = 0
    in_trade = False
    active_sign = 0

    for pos in positions:
        if pos == 0:
            in_trade = False
            active_sign = 0
            continue

        current_sign = 1 if pos > 0 else -1
        if not in_trade:
            count += 1
            in_trade = True
            active_sign = current_sign
        elif current_sign != active_sign:
            count += 1
            active_sign = current_sign

    return count


def hit_rate(close: pd.Series, positions: pd.Series) -> float:
    """Kârlı işlemlerin toplam işlem sayısına oranını hesaplar.

    Her işlem dizisi için günlük getiriler bileşik olarak hesaplanır: Π(1 + pozisyon * getiri) - 1.
    Açığa satış işlemleri (negatif pozisyon) fiyat düşerken kâr yazar.
    """
    if len(close) != len(positions):
        raise ValueError("close ve positions uzunlukları aynı olmalıdır.")

    if positions.empty:
        return np.nan

    trade_returns = []
    current_trade_compound = 1.0
    in_trade = False
    active_sign = 0

    for i in range(len(positions) - 1):
        pos = positions.iloc[i]

        if pos == 0:
            if in_trade:
                trade_returns.append(current_trade_compound - 1.0)
                in_trade = False
                active_sign = 0
            continue

        current_sign = 1 if pos > 0 else -1
        if not in_trade:
            in_trade = True
            active_sign = current_sign
            current_trade_compound = 1.0
        elif current_sign != active_sign:
            # İşaret değişti: eskiyi kaydet, yeniye başla
            trade_returns.append(current_trade_compound - 1.0)
            active_sign = current_sign
            current_trade_compound = 1.0

        # Günlük getiriyi uygula (i. gündeki pozisyon, i+1. gündeki fiyat hareketini yakalar)
        p_ret = (close.iloc[i + 1] / close.iloc[i]) - 1.0
        current_trade_compound *= (1.0 + pos * p_ret)

    # Son gün: döngü son günü işlemez (getirisi yok). trade_count ile aynı işlemleri saymak için
    # son gün başlayan işlem getirisi 0 olan (kârsız) bir işlem olarak eklenir.
    last = positions.iloc[-1]
    last_sign = 0 if last == 0 else (1 if last > 0 else -1)
    if in_trade and last_sign != active_sign:
        trade_returns.append(current_trade_compound - 1.0)
        in_trade = False
    if in_trade:
        trade_returns.append(current_trade_compound - 1.0)
    elif last_sign != 0:
        trade_returns.append(0.0)

    if not trade_returns:
        return np.nan

    profitable_trades = sum(1 for ret in trade_returns if ret > 0)
    return float(profitable_trades / len(trade_returns))
