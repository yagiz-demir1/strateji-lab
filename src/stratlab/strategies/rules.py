"""Kural kurucu: göstergelerden giriş ve çıkış kuralıyla özel strateji (G-042).

Bir kural "sol taraf, işlem, sağ taraf" biçimindedir; örnek: "rsi(14) < 30" ya da
"close crosses_above sma(50)". Giriş kuralı doğru olduğu gün pozisyon 1, çıkış kuralı doğru
olduğu gün 0 olur; arada önceki pozisyon korunur (G-013'teki threshold_positions mantığı).
"""

from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd

from stratlab.indicators.macd import macd
from stratlab.indicators.moving_averages import ema, sma
from stratlab.indicators.oscillators import cci, stochastic, williams_r
from stratlab.indicators.rsi import rsi
from stratlab.indicators.trend import adx

INDICATOR_NAMES = ["close", "sma", "ema", "rsi", "macd", "stochastic", "williams_r", "cci", "adx"]
OPERATORS = [">", "<", "crosses_above", "crosses_below"]


@dataclass
class IndicatorSpec:
    """Bir fiyat ya da gösterge serisinin tanımı: adı, parametreleri ve (çok sütunluysa) sütunu."""

    name: str
    params: dict = field(default_factory=dict)
    column: str | None = None


@dataclass
class Rule:
    """Giriş ya da çıkış kuralı: left op right (right bir gösterge ya da sayı)."""

    left: IndicatorSpec
    op: str
    right: "IndicatorSpec | float"


def spec_from_period(name: str, period: int) -> IndicatorSpec:
    """Arayüzdeki tek "periyot" kutusundan gösterge tanımı kurar.

    close parametresizdir; macd varsayılan 12/26/9 kullanır; stochastic için periyot %K penceresidir.
    """
    if name == "close":
        return IndicatorSpec("close")
    if name == "macd":
        return IndicatorSpec("macd")
    if name == "stochastic":
        return IndicatorSpec("stochastic", {"k": int(period), "d": 3})
    return IndicatorSpec(name, {"window": int(period)})


def indicator_series(prices: pd.DataFrame, spec: IndicatorSpec) -> pd.Series:
    """Tanıma göre fiyat ya da gösterge serisini hesaplar (G-002, G-012, G-022, G-040, G-041)."""
    close = prices["close"]
    p = spec.params
    if spec.name == "close":
        return close
    if spec.name == "sma":
        return sma(close, window=p.get("window", 20))
    if spec.name == "ema":
        return ema(close, window=p.get("window", 20))
    if spec.name == "rsi":
        return rsi(close, window=p.get("window", 14))
    if spec.name == "macd":
        df = macd(close, fast=p.get("fast", 12), slow=p.get("slow", 26), signal=p.get("signal", 9))
        return df[spec.column or "macd"]
    if spec.name == "stochastic":
        df = stochastic(prices["high"], prices["low"], close, k=p.get("k", 14), d=p.get("d", 3))
        return df[spec.column or "k"]
    if spec.name == "williams_r":
        return williams_r(prices["high"], prices["low"], close, window=p.get("window", 14))
    if spec.name == "cci":
        return cci(prices["high"], prices["low"], close, window=p.get("window", 20))
    if spec.name == "adx":
        df = adx(prices["high"], prices["low"], close, window=p.get("window", 14))
        return df[spec.column or "adx"]
    raise ValueError(f"Bilinmeyen gösterge: {spec.name}")


def rule_signal(prices: pd.DataFrame, rule: Rule) -> pd.Series:
    """Kuralın her gün doğru (True) ya da yanlış (False) olduğunu döndürür; gösterge NaN ise False."""
    left = indicator_series(prices, rule.left)
    if isinstance(rule.right, IndicatorSpec):
        right = indicator_series(prices, rule.right)
    else:
        right = pd.Series(float(rule.right), index=prices.index)

    if rule.op == ">":
        result = left > right
    elif rule.op == "<":
        result = left < right
    elif rule.op == "crosses_above":
        result = (left.shift(1) <= right.shift(1)) & (left > right)
    elif rule.op == "crosses_below":
        result = (left.shift(1) >= right.shift(1)) & (left < right)
    else:
        raise ValueError(f"Bilinmeyen işlem: {rule.op}")
    return result.fillna(False).astype(bool)


def rule_positions(prices: pd.DataFrame, entry: Rule, exit: Rule) -> pd.Series:
    """Giriş kuralı doğru olunca 1, çıkış kuralı doğru olunca 0; arada önceki pozisyon korunur."""
    entry_signal = rule_signal(prices, entry).to_numpy()
    exit_signal = rule_signal(prices, exit).to_numpy()
    # Giriş günü 1, (giriş yoksa) çıkış günü 0, diğer günler önceki pozisyon: olayları yazıp ileri doldurmak
    # eski gün gün döngüyle aynı sonucu verir (giriş öncelikli; başlangıç 0).
    events = np.where(entry_signal, 1.0, np.where(exit_signal, 0.0, np.nan))
    positions = pd.Series(events, index=prices.index).ffill().fillna(0.0).astype(int)
    return positions


def rule_to_dict(rule: Rule) -> dict:
    """Kuralı deneme kaydı için JSON'a çevrilebilir sözlüğe dönüştürür."""
    return asdict(rule)
