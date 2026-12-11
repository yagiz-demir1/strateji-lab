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


# --- 11.12 (Yağız, G-171): ikinci paket ------------------------------------------------------------------
# VWAP, Pivot, Bollinger %B ve bant genişliği, Chandelier çıkışı, Sıkışma, Tarihsel oynaklık, KAMA, Z-skor,
# Doğrusal regresyon kanalı, A/D çizgisi. Hepsi sadece geçmiş mumlara bakar.

# Dönem kodu (VWAP ve Pivot): 0 gün, 1 hafta, 2 ay, 3 yıl. Ayar penceresi sayı aldığı için kod sayıdır.
PERIOD_NAMES = {0: "gün", 1: "hafta", 2: "ay", 3: "yıl"}


def _period_keys(index, period: int) -> np.ndarray:
    """Her mumun ait olduğu dönemin anahtarı (aynı gün/hafta/ay/yıl → aynı sayı)."""
    if period != int(period) or int(period) not in PERIOD_NAMES:
        raise ValueError("period 0 (gün), 1 (hafta), 2 (ay) ya da 3 (yıl) olmalıdır.")
    if not isinstance(index, pd.DatetimeIndex):
        raise ValueError("Dönemli göstergeler tarih sıralı mum ister.")
    if index.tz is not None:
        index = index.tz_localize(None)
    period = int(period)
    days = np.asarray(index.values.astype("datetime64[D]").astype(np.int64))  # 1970'ten beri gün
    if period == 0:
        return days
    if period == 1:
        return days - np.asarray(index.weekday)  # haftanın pazartesisi
    if period == 2:
        return np.asarray(index.year * 12 + index.month)
    return np.asarray(index.year)


def vwap(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series, period: int = 1) -> pd.Series:
    """Hacim ağırlıklı ortalama fiyat; her dönemin (gün/hafta/ay/yıl) ilk mumunda sıfırlanır. Tipik fiyat kullanılır."""
    keys = _period_keys(close.index, period)
    typical = (high + low + close) / 3
    weighted = (typical * volume).groupby(keys).cumsum()
    total = volume.groupby(keys).cumsum()
    result = weighted / total.where(total != 0)
    result.index = close.index
    return result


def _previous_key(key: int, period: int) -> int:
    """Takvimde hemen önceki dönemin anahtarı (_period_keys biçiminde)."""
    if period == 1:
        return key - 7
    return key - 1  # gün, ay (yıl·12 + ay) ve yıl  # ay (yıl·12 + ay) ve yıl


def pivot(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 1) -> pd.DataFrame:
    """Klasik pivot noktaları: takvimde hemen önceki dönemin en yüksek, en düşük ve son kapanışından.

    P = (Y + D + K) / 3, R1 = 2P − D, S1 = 2P − Y, R2 = P + (Y − D), S2 = P − (Y − D).
    Verideki ilk dönem yarım olabilir: onun değerleri kullanılmaz. Önceki dönemde hiç mum yoksa (tatil haftası,
    gün dönemi için hafta sonu sonrası pazartesi hariç) değer boştur; gün döneminde önceki **işlem** günü esas alınır.
    """
    period = int(period) if period == int(period) else period
    keys = pd.Series(_period_keys(close.index, period), index=close.index)
    frame = pd.DataFrame({"high": high, "low": low, "close": close, "key": keys})
    stats = frame.groupby("key", sort=False).agg(high=("high", "max"), low=("low", "min"), close=("close", "last"))
    previous = stats.shift(1)  # her dönem bir öncekinin değerlerini kullanır
    previous.iloc[:1] = np.nan  # ilk dönemin öncesi yok
    if len(stats) > 1:
        previous.iloc[1:2] = np.nan  # ilk dönem yarım olabilir: ondan pivot üretilmez
    if period != 0:  # gün dönemi hariç: önceki dönem takvimde hemen önceki olmalı (boşluk varsa değer yok)
        keys_arr = stats.index.to_numpy()
        gap = np.r_[True, keys_arr[:-1] != np.array([_previous_key(k, period) for k in keys_arr[1:]])]
        previous.loc[gap] = np.nan
    rows = previous.loc[keys.to_numpy()]
    h, lo, c = rows["high"].to_numpy(), rows["low"].to_numpy(), rows["close"].to_numpy()
    p = (h + lo + c) / 3
    return pd.DataFrame({"p": p, "r1": 2 * p - lo, "s1": 2 * p - h, "r2": p + (h - lo), "s2": p - (h - lo)},
                        index=close.index)


def _bands(close: pd.Series, window: int, k: float) -> tuple[pd.Series, pd.Series, pd.Series]:
    _check_window(window)
    mid = close.rolling(window).mean()
    std = close.rolling(window).std(ddof=0)
    return mid, mid + k * std, mid - k * std


def bollinger_b(close: pd.Series, window: int = 20, k: float = 2.0) -> pd.Series:
    """Bollinger %B: fiyat alt bantta 0, üst bantta 1."""
    _mid, upper, lower = _bands(close, window, k)
    width = upper - lower
    return (close - lower) / width.where(width != 0)


def bollinger_width(close: pd.Series, window: int = 20, k: float = 2.0) -> pd.Series:
    """Bollinger bant genişliği: (üst − alt) / orta, yüzde."""
    mid, upper, lower = _bands(close, window, k)
    return 100 * (upper - lower) / mid.where(mid != 0)


def chandelier(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 22, mult: float = 3.0) -> pd.DataFrame:
    """Chandelier çıkışı: uzun için en yüksek − mult·ATR, kısa için en düşük + mult·ATR."""
    _check_window(window)
    band = mult * atr(high, low, close, window=window)
    return pd.DataFrame({"long": high.rolling(window).max() - band, "short": low.rolling(window).min() + band},
                        index=close.index)


def _linreg_end(series: pd.Series, window: int, spread: bool = True) -> tuple[pd.Series, pd.Series | None]:
    """Son window mumdan geçen en küçük kareler doğrusunun son mumdaki değeri ve (spread ise) artıkların std'si."""
    x = np.arange(window, dtype=float)
    x_mean = x.mean()
    x_var = ((x - x_mean) ** 2).sum()

    def end(values):
        slope = np.dot(x - x_mean, values - values.mean()) / x_var
        return values.mean() + slope * (x[-1] - x_mean)

    def resid_std(values):
        slope = np.dot(x - x_mean, values - values.mean()) / x_var
        fitted = values.mean() + slope * (x - x_mean)
        return float(np.sqrt(np.mean((values - fitted) ** 2)))

    rolling = series.rolling(window)
    return rolling.apply(end, raw=True), (rolling.apply(resid_std, raw=True) if spread else None)


def linreg(close: pd.Series, window: int = 50, mult: float = 2.0) -> pd.DataFrame:
    """Doğrusal regresyon kanalı: son window mumun doğrusu (son noktası) ± mult · artıkların standart sapması."""
    _check_window(window, 2)
    mid, spread = _linreg_end(close, window)
    return pd.DataFrame({"mid": mid, "upper": mid + mult * spread, "lower": mid - mult * spread}, index=close.index)


def squeeze(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 20, k: float = 2.0,
            mult: float = 1.5) -> pd.DataFrame:
    """Sıkışma: Bollinger bandı (k) Keltner kanalının (SMA ± mult·ATR) içindeyse `sikisma` 1, değilse 0.

    `hist`: kapanışın (Donchian ortası + SMA) / 2'den farkının doğrusal regresyon değeri; yön için.
    """
    _check_window(window, 2)
    mid, upper, lower = _bands(close, window, k)
    band = mult * atr(high, low, close, window=window)
    inside = (upper < mid + band) & (lower > mid - band)
    on = inside.astype(float).where(mid.notna() & band.notna())
    base = ((high.rolling(window).max() + low.rolling(window).min()) / 2 + mid) / 2
    hist, _ = _linreg_end(close - base, window, spread=False)
    return pd.DataFrame({"hist": hist, "sikisma": on}, index=close.index)


def bars_per_year(index) -> float:
    """Mum aralığından yıldaki mum sayısı: günlük 252, haftalık 52, aylık 12; gün içinde günlük mum sayısı × 252."""
    if not isinstance(index, pd.DatetimeIndex) or len(index) < 2:
        return 252.0
    step = pd.Series(index).diff().median()
    if step >= pd.Timedelta(days=25):
        return 12.0
    if step >= pd.Timedelta(days=5):
        return 52.0
    if step >= pd.Timedelta(hours=20):
        return 252.0
    per_day = pd.Series(1, index=index).groupby(index.normalize()).size().median()
    return 252.0 * float(per_day)


def hist_vol(close: pd.Series, window: int = 20, annual: float = 0) -> pd.Series:
    """Tarihsel oynaklık: log getirilerin standart sapması (ddof=1) × √annual, yüzde.

    annual 0 ise yıldaki mum sayısı mum aralığından bulunur (`bars_per_year`); haftalık grafikte √52 kullanılır.
    """
    _check_window(window, 2)
    if not annual:
        annual = bars_per_year(close.index)
    returns = np.log(close / close.shift(1))
    return returns.rolling(window).std(ddof=1) * math.sqrt(annual) * 100


def kama(close: pd.Series, window: int = 10, fast: int = 2, slow: int = 30) -> pd.Series:
    """Kaufman uyarlanabilir ortalaması: trendde hızlı (fast), gürültüde yavaş (slow) EMA gibi davranır."""
    _check_window(window)
    _check_window(fast)
    _check_window(slow)
    if fast >= slow:
        raise ValueError("fast, slow'dan küçük olmalıdır.")
    values = close.to_numpy(dtype=float)
    change = np.abs(close - close.shift(window)).to_numpy()
    noise = close.diff().abs().rolling(window).sum().to_numpy()
    fast_sc, slow_sc = 2 / (fast + 1), 2 / (slow + 1)
    out = np.full(len(values), np.nan)
    previous = np.nan
    for i in range(len(values)):
        if i < window - 1 or np.isnan(values[i]):
            continue
        if np.isnan(previous):
            previous = values[i]  # ilk değer: kapanış
        else:
            er = change[i] / noise[i] if noise[i] > 0 else 0.0
            if np.isnan(er):
                er = 0.0
            sc = (er * (fast_sc - slow_sc) + slow_sc) ** 2
            previous = previous + sc * (values[i] - previous)
        out[i] = previous
    return pd.Series(out, index=close.index)


def zscore(close: pd.Series, window: int = 20) -> pd.Series:
    """Z-skor: kapanışın ortalamadan kaç standart sapma (ddof=0) uzakta olduğu."""
    _check_window(window, 2)
    std = close.rolling(window).std(ddof=0)
    return (close - close.rolling(window).mean()) / std.where(std != 0)


def ad_line(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series) -> pd.Series:
    """Birikim/Dağıtım (A/D) çizgisi: ((K − D) − (Y − K)) / (Y − D) · hacim toplamı. Aralık 0 ise katkı 0."""
    span = high - low
    flow = ((close - low) - (high - close)) / span.where(span != 0)
    return (flow.fillna(0.0) * volume).cumsum()
