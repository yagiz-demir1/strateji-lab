"""Üst zaman dilimi (çoklu zaman dilimi, 08.12): günlük mumlarda haftalık ve aylık fiyat ve göstergeler.

Kural (geleceğe bakmamak için): bir haftanın ya da ayın değeri, o dönem takvimde bittikten sonraki ilk günden
itibaren kullanılır. Örnek: 1–5 Ocak haftasının kapanışı 8 Ocak pazartesiden itibaren görünür; hafta içinde
henüz bitmemiş haftanın "gelişen" değeri kullanılmaz. Böylece veri herhangi bir günde kesildiğinde hesap,
tam verideki aynı günlerin değeriyle aynı çıkar (`lookahead_dates` denetimi geçer).

Bedeli: cuma kapanışındaki haftalık değer ancak pazartesi kullanılabilir (bir gün gecikme).

Hesap motoru: grafik (`/api/indicator?source_timeframe=1w`), strateji kodu (`g.haftalik.sma(20)`,
`f.haftalik.close`) ve kural kurucu aynı fonksiyonları kullanır.
"""

import pandas as pd

from vela.indicators import registry

# Üst zaman dilimi kodu → pandas dönem kuralı. Etiket dönemin son takvim günüdür (pazar ya da ayın son günü).
PERIOD_RULES = {"1w": "W-SUN", "1mo": "ME"}
TIMEFRAME_NAMES = {"1w": "haftalık", "1mo": "aylık"}
# Strateji kodundaki adlar: g.haftalik.sma(20), f.aylik.close
CODE_NAMES = {"1w": "haftalik", "1mo": "aylik"}
_ORDER = ["1h", "2h", "4h", "1d", "1w", "1mo"]
_AGGREGATION = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}


def is_higher(source: str, chart: str) -> bool:
    """`source` zaman dilimi `chart`'tan büyük mü (ör. haftalık > günlük)?"""
    if source not in _ORDER or chart not in _ORDER:
        return False
    return _ORDER.index(source) > _ORDER.index(chart)


def _check(timeframe: str) -> str:
    if timeframe not in PERIOD_RULES:
        raise ValueError(f"Bilinmeyen üst zaman dilimi: {timeframe!r}. Geçerli: {', '.join(PERIOD_RULES)}")
    return PERIOD_RULES[timeframe]


def higher_bars(prices: pd.DataFrame, timeframe: str) -> pd.DataFrame:
    """Haftalık ya da aylık mumlar; tarih dönemin son takvim günüdür (veri olmayan dönem yok).

    Son satır henüz bitmemiş dönem olabilir; `align` onu dönem bitmeden kullanmaz.
    """
    rule = _check(timeframe)
    columns = [c for c in _AGGREGATION if c in prices.columns]
    if prices.empty:
        return prices[columns].copy()
    bars = prices[columns].resample(rule).agg({c: _AGGREGATION[c] for c in columns})
    return bars.dropna(subset=["close"])


def align(values: pd.Series | pd.DataFrame, target_index: pd.DatetimeIndex) -> pd.Series | pd.DataFrame:
    """Dönem sonu tarihli değerleri hedef mumlara yazar: her mum, kendi gününden önce biten son dönemin değerini alır.

    Dönem pazar (ya da ayın son günü) biter; değer ertesi günün başından (00:00) itibaren kullanılır.
    """
    if len(values) == 0:
        return values.reindex(target_index)
    available = values.index + pd.Timedelta(days=1)
    position = available.searchsorted(target_index, side="right") - 1
    known = position >= 0
    picked = values.iloc[position.clip(min=0)]
    picked.index = target_index
    return picked.where(pd.Series(known, index=target_index), axis=0)


def higher_prices(prices: pd.DataFrame, timeframe: str) -> pd.DataFrame:
    """Her mum için en son biten haftanın/ayın açılış, en yüksek, en düşük, kapanış ve hacmi."""
    return align(higher_bars(prices, timeframe), prices.index)


def higher_indicator(prices: pd.DataFrame, timeframe: str, name: str, **params) -> pd.DataFrame:
    """Göstergeyi haftalık/aylık mumlarda hesaplar ve günlük mumlara yazar (sütunlar göstergenin çıktıları)."""
    bars = higher_bars(prices, timeframe)
    result = registry.compute(name, bars, **params)
    return align(result, prices.index)
