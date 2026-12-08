"""Piyasa rejimi (07.12): her günü yükseliş, düşüş ya da yatay olarak işaretler.

Kural basit ve açıklanabilir olsun diye tek bir uzun ortalamaya dayanır:

1. Uzun ortalama: kapanışların 200 günlük basit ortalaması (SMA 200).
2. Ortalamanın eğimi: ortalamanın son 20 günde yüzde kaç değiştiği.
3. Ham rejim:
   - Yükseliş: kapanış ortalamanın üstünde VE ortalama 20 günde en az %1 yükselmiş.
   - Düşüş: kapanış ortalamanın altında VE ortalama 20 günde en az %1 düşmüş.
   - Yatay: diğer bütün günler (trend yok ya da fiyat ile ortalama çelişiyor).
4. Onay: rejim, yeni ham rejim art arda 5 gün sürünce değişir (tek günlük sıçramalar bölge açmasın).

Her gün sadece o güne kadarki kapanışlarla hesaplanır (geleceğe bakmaz). İlk 219 gün (ortalama ve eğim
için gereken veri) rejimsizdir. Bir günün getirisi, bir önceki kapanışta bilinen rejime yazılır; böylece
"stratejinin hangi rejimde kazandığı" sonucu gerçekte de bilinebilecek bilgiyle bulunur.
"""

import pandas as pd

UP = "yukselis"
DOWN = "dusus"
FLAT = "yatay"
ORDER = (UP, DOWN, FLAT)
NAMES = {UP: "Yükseliş", DOWN: "Düşüş", FLAT: "Yatay"}

WINDOW = 200  # uzun ortalamanın gün sayısı
SLOPE_DAYS = 20  # eğimin ölçüldüğü gün sayısı
SLOPE_THRESHOLD = 0.01  # eğim eşiği: 20 günde %1
CONFIRM_DAYS = 5  # rejim değişimi için art arda gün sayısı

# Ekranda ve raporda yöntemin kısa anlatımı.
METHOD_TEXT = (f"Kapanış {WINDOW} günlük ortalamanın üstünde ve ortalama {SLOPE_DAYS} günde en az "
               f"%{SLOPE_THRESHOLD * 100:g} yükselmişse yükseliş; altında ve en az %{SLOPE_THRESHOLD * 100:g} "
               f"düşmüşse düşüş; diğer günler yatay. Rejim, yenisi {CONFIRM_DAYS} gün sürünce değişir.")


def raw_regime(close: pd.Series, window: int = WINDOW, slope_days: int = SLOPE_DAYS,
               slope_threshold: float = SLOPE_THRESHOLD) -> pd.Series:
    """Onaysız günlük rejim (UP, DOWN, FLAT); veri yetmeyen günler None."""
    average = close.rolling(window, min_periods=window).mean()
    slope = average / average.shift(slope_days) - 1
    result = pd.Series(FLAT, index=close.index, dtype=object)
    result[(close > average) & (slope >= slope_threshold)] = UP
    result[(close < average) & (slope <= -slope_threshold)] = DOWN
    result[slope.isna()] = None
    return result


def confirmed(raw: pd.Series, days: int = CONFIRM_DAYS) -> pd.Series:
    """Rejim, yeni ham rejim art arda `days` gün sürünce değişir; ilk geçerli gün doğrudan alınır."""
    values = []
    current = None
    candidate = None
    streak = 0
    for value in raw:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            values.append(current)
            continue
        if current is None:
            current = value
        elif value == current:
            candidate, streak = None, 0
        else:
            if value == candidate:
                streak += 1
            else:
                candidate, streak = value, 1
            if streak >= days:
                current, candidate, streak = value, None, 0
        values.append(current)
    return pd.Series(values, index=raw.index, dtype=object)


def market_regime(close: pd.Series) -> pd.Series:
    """Her günün onaylı rejimi (UP, DOWN, FLAT ya da None); sadece o güne kadarki kapanışlarla."""
    return confirmed(raw_regime(close.astype(float)))


def regime_segments(regimes: pd.Series) -> list[dict]:
    """Art arda aynı rejimdeki günleri bölgelere toplar: [{regime, start, end}] (tarihler YYYY-AA-GG).

    Rejimsiz bir gün araya girerse bölge orada kapanır.
    """
    segments: list[dict] = []
    open_segment = None
    for day, value in regimes.items():
        if value is None or (isinstance(value, float) and pd.isna(value)):
            open_segment = None
            continue
        text = pd.Timestamp(day).date().isoformat()
        if open_segment is not None and open_segment["regime"] == value:
            open_segment["end"] = text
        else:
            open_segment = {"regime": value, "start": text, "end": text}
            segments.append(open_segment)
    return segments


def regime_breakdown(equity: pd.Series, benchmark: pd.Series, regimes: pd.Series,
                     positions: pd.Series) -> list[dict]:
    """Stratejinin ve al-tut'un her rejimdeki bileşik getirisi.

    Gün t'nin getirisi, gün t−1 kapanışındaki rejime yazılır (o an bilinen rejim). Döner (sıra: yükseliş,
    düşüş, yatay): regime, name, days (getiri günü), share (günlerin payı), strategy_return,
    benchmark_return, in_market (günün başında pozisyonda olunan günlerin payı). Günü olmayan rejimde
    getiriler None.
    """
    labels = regimes.reindex(equity.index).shift(1)
    strategy_daily = equity.pct_change()
    benchmark_daily = benchmark.reindex(equity.index).pct_change()
    held = positions.reindex(equity.index).fillna(0).shift(1).fillna(0) != 0
    valid = labels.notna() & strategy_daily.notna()
    total = int(valid.sum())
    rows = []
    for regime in ORDER:
        mask = valid & (labels == regime)
        days = int(mask.sum())
        rows.append({
            "regime": regime,
            "name": NAMES[regime],
            "days": days,
            "share": days / total if total else 0.0,
            "strategy_return": float((1 + strategy_daily[mask]).prod() - 1) if days else None,
            "benchmark_return": float((1 + benchmark_daily[mask].fillna(0)).prod() - 1) if days else None,
            "in_market": float(held[mask].mean()) if days else None,
        })
    return rows


def current_regime(regimes: pd.Series) -> str | None:
    """Son günün rejimi (yoksa None)."""
    valid = regimes.dropna()
    return valid.iloc[-1] if len(valid) else None
