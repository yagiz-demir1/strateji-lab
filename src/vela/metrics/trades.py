"""İşlem sayısı ve isabet oranı metrikleri (G-017, G-044)."""

import numpy as np
import pandas as pd


def _signs(positions: pd.Series) -> np.ndarray:
    """Pozisyon işaretleri: pozitif 1, sıfır 0, diğerleri (negatif ve NaN) -1."""
    p = positions.to_numpy(dtype=float)
    return np.where(p > 0, 1, np.where(p == 0, 0, -1))


def _trade_starts(signs: np.ndarray) -> np.ndarray:
    """İşlemin başladığı günler: pozisyon var ve işareti önceki günden farklı (önceki gün nakit dahil)."""
    previous = np.concatenate(([0], signs[:-1]))
    return (signs != 0) & (signs != previous)


def trade_start_indices(positions: pd.Series) -> np.ndarray:
    """İşlemlerin başladığı günlerin sıra numaraları (`trade_count` ile aynı işlemler; G-137 Monte Carlo)."""
    if positions.empty:
        return np.array([], dtype=int)
    return np.flatnonzero(_trade_starts(_signs(positions)))


def trade_count(positions: pd.Series) -> int:
    """Stratejinin yaptığı toplam işlem sayısını hesaplar.

    Aynı işaretli (pozitif veya negatif) kesintisiz pozisyon dizisi tek bir işlemdir.
    İşaret değişimi (örn. -1'den 0.5'e) eski işlemin bitip yenisinin başladığını gösterir.
    Büyüklük değişimi (0.5 -> 1) yeni işlem sayılmaz.
    """
    if positions.empty:
        return 0
    return int(np.count_nonzero(_trade_starts(_signs(positions))))


def hit_rate(close: pd.Series, positions: pd.Series) -> float:
    """Kârlı işlemlerin toplam işlem sayısına oranını hesaplar.

    Her işlem dizisi için günlük getiriler bileşik olarak hesaplanır: Π(1 + pozisyon * getiri) - 1.
    i. gündeki pozisyon i+1. gündeki fiyat hareketini kazanır; son günün pozisyonunun getirisi yoktur,
    bu yüzden son gün başlayan işlem getirisi 0 olan (kârsız) bir işlem sayılır (trade_count ile aynı
    işlemler sayılır). Açığa satış işlemleri (negatif pozisyon) fiyat düşerken kâr yazar.
    """
    if len(close) != len(positions):
        raise ValueError("close ve positions uzunlukları aynı olmalıdır.")
    if positions.empty:
        return np.nan

    signs = _signs(positions)
    starts = _trade_starts(signs)
    if not starts.any():
        return np.nan

    p = positions.to_numpy(dtype=float)
    c = close.to_numpy(dtype=float)
    factors = np.ones(len(p))
    factors[:-1] = 1.0 + p[:-1] * (c[1:] / c[:-1] - 1.0)

    active = signs != 0
    trade_ids = np.cumsum(starts)[active]
    segment_starts = np.concatenate(([0], np.flatnonzero(np.diff(trade_ids)) + 1))
    # Her işlemin çarpanları sırayla çarpılır (np.multiply.reduceat soldan sağa çarpar).
    trade_returns = np.multiply.reduceat(factors[active], segment_starts) - 1.0
    return float(np.count_nonzero(trade_returns > 0) / len(trade_returns))
