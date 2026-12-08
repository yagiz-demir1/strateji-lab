"""Ek göstergeler (08.12, Yağız: "daha fazla indikatör").

Hepsi sadece geçmiş mumlara bakar (geleceğe bakmama testi kayıttaki her göstergeyi denetler).
Hareketli ortalamalar: WMA, Hull, DEMA, TEMA, VWMA. Trend: Parabolik SAR, Supertrend, Aroon.
Momentum: ROC, Momentum, Stokastik RSI, Awesome Oscillator. Hacim: MFI, Chaikin Para Akışı. Oynaklık: standart sapma.
"""

import math

import numpy as np
import pandas as pd

from vela.indicators.atr import atr
from vela.indicators.moving_averages import ema
from vela.indicators.rsi import rsi


def _check_window(window: int, least: int = 1) -> None:
    if window < least:
        raise ValueError(f"window değeri {least}'den küçük olamaz.")


def wma(series: pd.Series, window: int = 20) -> pd.Series:
    """Ağırlıklı hareketli ortalama: en yeni fiyatın ağırlığı window, en eskinin 1."""
    _check_window(window)
    weights = np.arange(1, window + 1, dtype=float)
    total = weights.sum()
    return series.rolling(window).apply(lambda values: float(np.dot(values, weights) / total), raw=True)


def hma(series: pd.Series, window: int = 20) -> pd.Series:
    """Hull hareketli ortalaması: WMA(2·WMA(n/2) − WMA(n), √n). Gecikmesi az, yine de yumuşak."""
    _check_window(window, 2)
    half = wma(series, max(1, window // 2))
    full = wma(series, window)
    return wma(2 * half - full, max(1, int(math.sqrt(window))))


def dema(series: pd.Series, window: int = 20) -> pd.Series:
    """Çift üstel ortalama: 2·EMA − EMA(EMA)."""
    first = ema(series, window)
    return 2 * first - ema(first, window)


def tema(series: pd.Series, window: int = 20) -> pd.Series:
    """Üçlü üstel ortalama: 3·EMA − 3·EMA(EMA) + EMA(EMA(EMA))."""
    first = ema(series, window)
    second = ema(first, window)
    return 3 * first - 3 * second + ema(second, window)


def vwma(close: pd.Series, volume: pd.Series, window: int = 20) -> pd.Series:
    """Hacim ağırlıklı hareketli ortalama: Σ(kapanış·hacim) / Σhacim. Hacim yoksa NaN."""
    _check_window(window)
    volume_sum = volume.rolling(window).sum()
    return (close * volume).rolling(window).sum() / volume_sum.where(volume_sum > 0)


def stddev(series: pd.Series, window: int = 20) -> pd.Series:
    """Standart sapma (anakütle, TradingView'deki gibi)."""
    _check_window(window, 2)
    return series.rolling(window).std(ddof=0)


def roc(series: pd.Series, window: int = 12) -> pd.Series:
    """Değişim oranı (%): bugünkü kapanışın window mum önceki kapanışa göre yüzde değişimi."""
    _check_window(window)
    previous = series.shift(window)
    return 100 * (series / previous.where(previous != 0) - 1)


def momentum(series: pd.Series, window: int = 10) -> pd.Series:
    """Momentum: bugünkü kapanış − window mum önceki kapanış."""
    _check_window(window)
    return series - series.shift(window)


def mfi(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series, window: int = 14) -> pd.Series:
    """Para Akışı Endeksi (0–100): hacimle ağırlıklı RSI. Tipik fiyat yükseldiği günlerin akışı pozitif sayılır."""
    _check_window(window)
    typical = (high + low + close) / 3
    flow = typical * volume
    change = typical.diff()
    positive = flow.where(change > 0, 0.0).rolling(window).sum()
    negative = flow.where(change < 0, 0.0).rolling(window).sum()
    total = positive + negative
    result = 100 * positive / total.where(total > 0)
    result.iloc[:window] = np.nan  # ilk değişim ikinci mumda: pencere window+1 mum ister
    return result


def cmf(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series, window: int = 20) -> pd.Series:
    """Chaikin Para Akışı (−1…1): kapanışın gün içi aralıktaki yeriyle ağırlıklı hacim, pencere toplamına bölünür."""
    _check_window(window)
    spread = high - low
    multiplier = ((close - low) - (high - close)) / spread.where(spread > 0)
    flow = multiplier.fillna(0.0) * volume
    volume_sum = volume.rolling(window).sum()
    return flow.rolling(window).sum() / volume_sum.where(volume_sum > 0)


def stoch_rsi(close: pd.Series, window: int = 14, stoch_window: int = 14, k: int = 3, d: int = 3) -> pd.DataFrame:
    """Stokastik RSI (0–100): RSI'ın son stoch_window mumdaki yerine stokastik uygulanır; %K ve %D yumuşatılır."""
    _check_window(stoch_window)
    _check_window(k)
    _check_window(d)
    strength = rsi(close, window)
    lowest = strength.rolling(stoch_window).min()
    highest = strength.rolling(stoch_window).max()
    spread = highest - lowest
    raw = 100 * (strength - lowest) / spread.where(spread > 0)
    percent_k = raw.rolling(k).mean()
    return pd.DataFrame({"k": percent_k, "d": percent_k.rolling(d).mean()}, index=close.index)


def aroon(high: pd.Series, low: pd.Series, window: int = 25) -> pd.DataFrame:
    """Aroon yukarı/aşağı (0–100): son window+1 mumdaki en yüksek/en düşük fiyattan bu yana geçen mum sayısı."""
    _check_window(window)
    span = window + 1
    since_high = high.rolling(span).apply(lambda values: span - 1 - int(np.argmax(values)), raw=True)
    since_low = low.rolling(span).apply(lambda values: span - 1 - int(np.argmin(values)), raw=True)
    return pd.DataFrame({"aroon_up": 100 * (window - since_high) / window,
                         "aroon_down": 100 * (window - since_low) / window}, index=high.index)


def awesome(high: pd.Series, low: pd.Series, fast: int = 5, slow: int = 34) -> pd.Series:
    """Awesome Oscillator: orta fiyatın (yüksek+düşük)/2 fast ve slow mumluk basit ortalamalarının farkı."""
    _check_window(fast)
    _check_window(slow)
    median = (high + low) / 2
    return median.rolling(fast).mean() - median.rolling(slow).mean()


def psar(high: pd.Series, low: pd.Series, step: float = 0.02, max_step: float = 0.2) -> pd.Series:
    """Parabolik SAR (Wilder): yükselişte fiyatın altında, düşüşte üstünde ilerleyen durdurma noktası.

    Başlangıç yönü ikinci mumun kapanışı yerine yüksek fiyatların karşılaştırmasıyla seçilir; SAR hiçbir zaman
    önceki iki mumun aralığının içine girmez. Fiyat SAR'ı geçince yön döner, SAR o dönemin uç noktasına atlar.
    """
    if not 0 < step <= max_step:
        raise ValueError("step 0'dan büyük ve max_step'ten küçük ya da eşit olmalı.")
    highs = high.to_numpy(dtype=float)
    lows = low.to_numpy(dtype=float)
    result = np.full(len(highs), np.nan)
    if len(highs) < 2:
        return pd.Series(result, index=high.index)
    rising = highs[1] >= highs[0]
    sar = lows[0] if rising else highs[0]
    extreme = highs[1] if rising else lows[1]
    factor = step
    result[1] = sar
    for i in range(2, len(highs)):
        sar = sar + factor * (extreme - sar)
        if rising:
            sar = min(sar, lows[i - 1], lows[i - 2])
            if lows[i] < sar:  # yön döner
                rising, sar, extreme, factor = False, extreme, lows[i], step
            elif highs[i] > extreme:
                extreme, factor = highs[i], min(factor + step, max_step)
        else:
            sar = max(sar, highs[i - 1], highs[i - 2])
            if highs[i] > sar:
                rising, sar, extreme, factor = True, extreme, highs[i], step
            elif lows[i] < extreme:
                extreme, factor = lows[i], min(factor + step, max_step)
        result[i] = sar
    return pd.Series(result, index=high.index)


def supertrend(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 10, mult: float = 3.0) -> pd.Series:
    """Supertrend: orta fiyat ± mult·ATR bantları; yükselişte alt bant, düşüşte üst bant gösterilir.

    Bantlar sadece trend yönünde sıkılaşır (alt bant düşmez, üst bant yükselmez); kapanış karşı bandı geçince yön döner.
    """
    if mult <= 0:
        raise ValueError("mult 0'dan büyük olmalı.")
    middle = ((high + low) / 2).to_numpy(dtype=float)
    width = mult * atr(high, low, close, window).to_numpy(dtype=float)
    closes = close.to_numpy(dtype=float)
    result = np.full(len(closes), np.nan)
    upper = lower = None
    rising = True
    for i in range(len(closes)):
        if np.isnan(width[i]):
            continue
        basic_upper, basic_lower = middle[i] + width[i], middle[i] - width[i]
        if upper is None:
            upper, lower = basic_upper, basic_lower
            rising = closes[i] >= middle[i]
        else:
            upper = basic_upper if basic_upper < upper or closes[i - 1] > upper else upper
            lower = basic_lower if basic_lower > lower or closes[i - 1] < lower else lower
            if rising and closes[i] < lower:
                rising = False
            elif not rising and closes[i] > upper:
                rising = True
        result[i] = lower if rising else upper
    return pd.Series(result, index=close.index)
