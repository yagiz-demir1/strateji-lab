"""ADX ve Ichimoku Cloud trend göstergeleri (G-041)."""

import numpy as np
import pandas as pd


def adx(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 14) -> pd.DataFrame:
    """Ortalama Yönsel Endeks (ADX), +DI ve -DI hesaplar (Wilder, 1978).

    Adımlar (G-022'deki RSI ile aynı başlatma; t = 1'den başlar çünkü önceki gün gerekir):
    1. +DM = yukarı hareket (high farkı), -DM = aşağı hareket (low farkı); büyük olan ve 0'dan büyükse sayılır.
       TR = max(high − low, |high − önceki kapanış|, |low − önceki kapanış|).
    2. İlk düzeltilmiş değer t = 1..window'un basit ortalaması (indeks window); sonra
       S_t = (S_{t−1} · (window − 1) + X_t) / window.
    3. +DI = 100 · S(+DM) / S(TR), -DI = 100 · S(-DM) / S(TR) (indeks window'dan itibaren).
    4. DX = 100 · |+DI − -DI| / (+DI + -DI); ilk ADX, ilk window DX'in ortalaması (indeks 2 · window − 1),
       sonra aynı Wilder yumuşatması.
    """
    if window < 1:
        raise ValueError("window en az 1 olmalıdır.")

    n = len(close)
    h, l, c = high.to_numpy(float), low.to_numpy(float), close.to_numpy(float)
    plus_di = np.full(n, np.nan)
    minus_di = np.full(n, np.nan)
    adx_values = np.full(n, np.nan)

    if n > window:
        up = h[1:] - h[:-1]
        down = l[:-1] - l[1:]
        plus_dm = np.where((up > down) & (up > 0), up, 0.0)
        minus_dm = np.where((down > up) & (down > 0), down, 0.0)
        tr = np.maximum.reduce([h[1:] - l[1:], np.abs(h[1:] - c[:-1]), np.abs(l[1:] - c[:-1])])

        s_tr, s_plus, s_minus = float(tr[:window].mean()), float(plus_dm[:window].mean()), float(minus_dm[:window].mean())
        # Wilder yumuşatması özyinelemelidir (her gün bir öncekine bağlı); döngü numpy dizisi yerine Python
        # listesi üzerinde döner (aynı IEEE işlemleri, sonuç bit bit aynı, ~4 kat hızlı).
        tr_l, plus_l, minus_l = tr.tolist(), plus_dm.tolist(), minus_dm.tolist()
        pdi, mdi, dx_l = [], [], []
        for i in range(window, n):  # i = veri indeksi; dizilerde i − 1
            if i > window:
                s_tr = (s_tr * (window - 1) + tr_l[i - 1]) / window
                s_plus = (s_plus * (window - 1) + plus_l[i - 1]) / window
                s_minus = (s_minus * (window - 1) + minus_l[i - 1]) / window
            p_val = 100.0 * s_plus / s_tr if s_tr > 0 else 0.0
            m_val = 100.0 * s_minus / s_tr if s_tr > 0 else 0.0
            total = p_val + m_val
            pdi.append(p_val)
            mdi.append(m_val)
            dx_l.append(100.0 * abs(p_val - m_val) / total if total > 0 else 0.0)
        plus_di[window:] = pdi
        minus_di[window:] = mdi
        dx = np.full(n, np.nan)
        dx[window:] = dx_l

        first_adx = 2 * window - 1
        if n > first_adx:
            current = float(dx[window:first_adx + 1].mean())
            adx_l = [current]
            for value in dx_l[first_adx + 1 - window:]:
                current = (current * (window - 1) + value) / window
                adx_l.append(current)
            adx_values[first_adx:] = adx_l

    return pd.DataFrame({"plus_di": plus_di, "minus_di": minus_di, "adx": adx_values}, index=close.index)


def ichimoku(high: pd.Series, low: pd.Series, close: pd.Series) -> pd.DataFrame:
    """Ichimoku Cloud bileşenlerini hesaplar (G-041).

    tenkan (9), kijun (26), senkou_a = (tenkan + kijun) / 2, senkou_b (52).
    Not: Geleceğe bakmamak (look-ahead bias) adına bulut ileriye kaydırılmaz ve chikou hesaplanmaz.
    """
    tenkan = (high.rolling(window=9).max() + low.rolling(window=9).min()) / 2.0
    kijun = (high.rolling(window=26).max() + low.rolling(window=26).min()) / 2.0
    senkou_a = (tenkan + kijun) / 2.0
    senkou_b = (high.rolling(window=52).max() + low.rolling(window=52).min()) / 2.0

    tenkan.name = "tenkan"
    kijun.name = "kijun"
    senkou_a.name = "senkou_a"
    senkou_b.name = "senkou_b"

    return pd.DataFrame({
        "tenkan": tenkan,
        "kijun": kijun,
        "senkou_a": senkou_a,
        "senkou_b": senkou_b
    }, index=close.index)
