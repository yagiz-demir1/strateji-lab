"""Piyasa özeti hesaplama modülü (G-134).

Piyasa özeti sayfası için dönem değişimleri, küçük grafik (sparkline) noktaları
ve politika faizi özetini hesaplar.
"""

from __future__ import annotations

from typing import Any

import numpy as np

import pandas as pd


def period_changes(close: pd.Series, points: bool = False) -> dict[str, Any]:
    """Kapanış serisinden farklı dönemlerdeki getiri değişimlerini hesaplar.

    NaN değerler atılır, tarihe göre sıralanır. Boş seri için ValueError("boş") verir.
    Dönemler: 1g (bir önceki geçerli gün), 1h (7 takvim günü önce), 1a (1 ay),
    3a (3 ay), ybb (önceki yılın 31 Aralık kapanışı), 1y (1 yıl).
    İlgili tarihte veya öncesinde veri yoksa değer None döner.

    `points=True` (tahvil getirisi gibi yüzde cinsinden seriler): değişim oran değil fark (puan) olarak verilir;
    getiri 4,00'dan 4,40'a çıkınca +0,40. Oranda taban sıfır ya da eksiyse değer None'dır, farkta hesaplanır.
    """
    if close is None or close.empty:
        raise ValueError("boş")

    s = close.dropna()
    if s.empty:
        raise ValueError("boş")

    s = s.sort_index()
    s.index = pd.to_datetime(s.index)

    last_dt = pd.Timestamp(s.index[-1])
    last_val = float(s.iloc[-1])
    last_date = last_dt.strftime("%Y-%m-%d")

    def _calc_change(target_dt: pd.Timestamp) -> float | None:
        base_val = s.asof(target_dt)
        if pd.isna(base_val):
            return None
        return _change(float(base_val))

    def _change(base_val: float) -> float | None:
        if points:
            return float(last_val - base_val)
        if base_val <= 0:
            return None
        return float(last_val / base_val - 1.0)

    # 1g: bir önceki geçerli kapanış
    change_1g = _change(float(s.iloc[-2])) if len(s) >= 2 else None

    # Diğer dönemler (asof ile hedef gün ya da öncesindeki son kapanış)
    change_1h = _calc_change(last_dt - pd.Timedelta(days=7))
    change_1a = _calc_change(last_dt - pd.DateOffset(months=1))
    change_3a = _calc_change(last_dt - pd.DateOffset(months=3))
    change_ybb = _calc_change(pd.Timestamp(year=last_dt.year - 1, month=12, day=31))
    change_1y = _calc_change(last_dt - pd.DateOffset(years=1))

    return {
        "last": last_val,
        "last_date": last_date,
        "1g": change_1g,
        "1h": change_1h,
        "1a": change_1a,
        "3a": change_3a,
        "ybb": change_ybb,
        "1y": change_1y,
    }


def sparkline(close: pd.Series, days: int = 90, points: int = 60) -> list[list[Any]]:
    """Son günlerin kapanışlarından küçük grafik (sparkline) için seyreltilmiş noktalar üretir.

    Son `days` takvim gününün kapanışlarını alır ve en çok `points` noktaya eşit aralıkla
    seyreltir. Son nokta her zaman son kapanıştır. Boş seri için [] döner.
    """
    if close is None or close.empty:
        return []

    s = close.dropna()
    if s.empty:
        return []

    s = s.sort_index()
    s.index = pd.to_datetime(s.index)

    last_dt = pd.Timestamp(s.index[-1])
    cutoff = last_dt - pd.Timedelta(days=days)
    window = s[s.index >= cutoff]

    if window.empty:
        window = s.iloc[-1:]

    n = len(window)
    if n <= points:
        selected = window
    else:
        # Eşit aralıkla seyreltme
        indices = np.round(np.linspace(0, n - 1, points)).astype(int)
        unique_indices = sorted(list(dict.fromkeys(indices)))
        selected = window.iloc[unique_indices]

    result: list[list[Any]] = []
    for dt, val in selected.items():
        result.append([pd.Timestamp(dt).strftime("%Y-%m-%d"), float(val)])
    return result


def rate_summary(rates: pd.Series, as_of: str | pd.Timestamp | None = None) -> dict[str, Any] | None:
    """Politika faizi serisinden son durum ve değişim özetini çıkarır.

    `as_of` tarihi verilirse o gün veya öncesindeki son karar ve bir önceki kararı özetler.
    Hiç karar bulunamazsa None döner.
    """
    if rates is None or rates.empty:
        return None

    s = rates.dropna()
    if s.empty:
        return None

    s = s.sort_index()
    s.index = pd.to_datetime(s.index)

    if as_of is not None:
        as_of_ts = pd.Timestamp(as_of)
        s = s[s.index <= as_of_ts]
        if s.empty:
            return None

    last_rate = float(s.iloc[-1])
    last_date = pd.Timestamp(s.index[-1]).strftime("%Y-%m-%d")

    if len(s) >= 2:
        prev_rate = float(s.iloc[-2])
        change = float(last_rate - prev_rate)
    else:
        prev_rate = None
        change = None

    return {
        "rate": last_rate,
        "since": last_date,
        "previous": prev_rate,
        "change": change,
    }
