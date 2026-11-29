"""Kural kurucu: göstergelerden giriş ve çıkış kuralıyla özel strateji (G-042, G-064).

Bir kural "sol taraf, işlem, sağ taraf" biçimindedir; örnek: "rsi(14) < 30" ya da
"close crosses_above sma(50)". Giriş kuralı doğru olduğu gün pozisyon 1, çıkış kuralı doğru
olduğu gün 0 olur; arada önceki pozisyon korunur (G-013'teki threshold_positions mantığı).
"""

from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd


class _IndicatorNamesList(list):
    """Kayıtlı tüm göstergeleri (eklentiler dahil) dinamik sunan liste."""

    def _refresh(self):
        try:
            from stratlab.indicators import registry

            names = ["close"]
            for n in registry.names():
                if n not in names:
                    names.append(n)
            super().clear()
            super().extend(names)
        except Exception:
            pass

    def __getitem__(self, item):
        self._refresh()
        return super().__getitem__(item)

    def __iter__(self):
        self._refresh()
        return super().__iter__()

    def __len__(self):
        self._refresh()
        return super().__len__()

    def __contains__(self, item):
        self._refresh()
        return super().__contains__(item)


INDICATOR_NAMES = _IndicatorNamesList()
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

    try:
        from stratlab.indicators import registry

        defn = registry.get(name)
        if "window" in defn.param_specs:
            return IndicatorSpec(name, {"window": int(period)})
        return IndicatorSpec(name)
    except Exception:
        return IndicatorSpec(name, {"window": int(period)})


def indicator_series(prices: pd.DataFrame, spec: IndicatorSpec) -> pd.Series:
    """Tanıma göre fiyat ya da gösterge serisini hesaplar (G-064)."""
    if spec.name == "close":
        return prices["close"]

    from stratlab.indicators import registry

    defn = registry.get(spec.name)
    df = registry.compute(spec.name, prices, **spec.params)
    col = spec.column if spec.column is not None else defn.outputs[0]
    return df[col]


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
    events = np.where(entry_signal, 1.0, np.where(exit_signal, 0.0, np.nan))
    positions = pd.Series(events, index=prices.index).ffill().fillna(0.0).astype(int)
    return positions


def rule_to_dict(rule: Rule) -> dict:
    """Kuralı deneme kaydı için JSON'a çevrilebilir sözlüğe dönüştürür."""
    return asdict(rule)
