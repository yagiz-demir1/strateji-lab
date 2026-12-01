"""Yerleşik stratejilerin kayıt sistemine eklenmesi (G-047).

Mevcut 5 strateji ve kural kurucu ("kural", G-042) burada kaydedilir. Fonksiyonlar fiyat tablosu alır;
verilmeyen parametreler specs.PARAM_SPECS varsayılanlarından gelir (parametresiz çağrı STRATEGIES ile aynı).
"""

import pandas as pd

from stratlab.strategies.bollinger_breakout import bollinger_breakout_positions
from stratlab.strategies.cards import CARDS
from stratlab.strategies.ma_crossover import ma_crossover_positions
from stratlab.strategies.macd_strategy import macd_positions
from stratlab.strategies.momentum import momentum_positions
from stratlab.strategies.registry import StrategyDef, register
from stratlab.strategies.rsi_reversion import rsi_reversion_positions
from stratlab.strategies.rules import IndicatorSpec, Rule, rule_positions
from stratlab.strategies.specs import PARAM_SPECS


def _close_strategy(fn, name):
    """Kapanış serisiyle çalışan fonksiyonu fiyat tablosu + varsayılan parametreli arayüze çevirir."""
    defaults = {key: spec["default"] for key, spec in PARAM_SPECS[name].items()}

    def positions(prices: pd.DataFrame, **params) -> pd.Series:
        return fn(prices["close"], **{**defaults, **params})

    positions.__name__ = f"{name}_positions"
    return positions


def _spec_from_dict(value):
    """Sözlük ya da sayıyı IndicatorSpec ya da sayıya çevirir (JSON deney tanımları için)."""
    if isinstance(value, dict):
        return IndicatorSpec(value["name"], dict(value.get("params", {})), value.get("column"))
    return float(value)


def rule_from_dict(data) -> Rule:
    """{"left": {...}, "op": ..., "right": {...} ya da sayı} sözlüğünü Rule'a çevirir (rule_to_dict'in tersi)."""
    if isinstance(data, Rule):
        return data
    return Rule(_spec_from_dict(data["left"]), data["op"], _spec_from_dict(data["right"]))


def _rule_strategy(prices: pd.DataFrame, entry, exit) -> pd.Series:
    """Kural kurucu: entry ve exit, Rule ya da sözlük (G-042)."""
    return rule_positions(prices, rule_from_dict(entry), rule_from_dict(exit))


_FUNCTIONS = {
    "ma_crossover": ma_crossover_positions,
    "rsi_reversion": rsi_reversion_positions,
    "momentum_12_1": momentum_positions,
    "bollinger_breakout": bollinger_breakout_positions,
    "macd": macd_positions,
}

for _name, _fn in _FUNCTIONS.items():
    register(StrategyDef(_name, _close_strategy(_fn, _name), PARAM_SPECS[_name], CARDS.get(_name)))

register(StrategyDef("kural", _rule_strategy, {}, None))

# G-069: formülle strateji ("formul") kayıt sistemine eklenir.
import stratlab.strategies.formula_strategy  # noqa: E402, F401
