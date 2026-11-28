"""Strateji kayıt sistemi ve eklenti yükleme modülü (G-047)."""

from collections.abc import Callable
from dataclasses import dataclass, field
import importlib
import inspect
from pathlib import Path
import sys
import pandas as pd


@dataclass
class StrategyDef:
    """Bir stratejinin tanım sınıfı."""
    name: str
    func: Callable
    param_specs: dict = field(default_factory=dict)
    card: object | None = None


_REGISTRY: dict[str, StrategyDef] = {}


def register(defn: StrategyDef) -> None:
    """Yeni bir strateji tanımı kaydeder. Aynı ad varsa ValueError fırlatır."""
    if defn.name in _REGISTRY:
        raise ValueError(f"Strateji zaten kayıtlı: {defn.name}")
    _REGISTRY[defn.name] = defn


def get(name: str) -> StrategyDef:
    """Kayıtlı strateji tanımını döndürür; yoksa KeyError."""
    if name not in _REGISTRY:
        raise KeyError(f"Kayıtlı strateji bulunamadı: {name}")
    return _REGISTRY[name]


def names() -> list[str]:
    """Kayıtlı bütün strateji adlarını döndürür."""
    return list(_REGISTRY.keys())


def load_plugins(plugins_dir: str | Path = "src/stratlab/strategies/plugins") -> None:
    """Belirtilen klasördeki eklenti modüllerini içe aktarır."""
    p = Path(plugins_dir)
    if not p.exists():
        return
    for py_file in p.glob("*.py"):
        if py_file.name.startswith("__"):
            continue
        module_name = f"stratlab.strategies.plugins.{py_file.stem}"
        if module_name in sys.modules:
            mod = sys.modules[module_name]
            importlib.reload(mod)
        else:
            mod = importlib.import_module(module_name)
        if hasattr(mod, "register_plugin"):
            mod.register_plugin()


# Mevcut stratejilerin otomatik kaydı için içe aktarma
from stratlab.strategies.ma_crossover import ma_crossover_positions
from stratlab.strategies.rsi_reversion import rsi_reversion_positions
from stratlab.strategies.momentum import momentum_positions
from stratlab.strategies.bollinger_breakout import bollinger_breakout_positions
from stratlab.strategies.macd_strategy import macd_positions
from stratlab.strategies.cards import CARDS
from stratlab.strategies.rules import rule_positions
from stratlab.ui.params import PARAM_SPECS


def _register_builtins():
    # ma_crossover
    register(StrategyDef(
        name="ma_crossover",
        func=lambda prices, **kwargs: ma_crossover_positions(prices["close"], **kwargs),
        param_specs=PARAM_SPECS.get("ma_crossover", {}),
        card=CARDS.get("ma_crossover")
    ))
    # rsi_reversion
    register(StrategyDef(
        name="rsi_reversion",
        func=lambda prices, **kwargs: rsi_reversion_positions(prices["close"], **kwargs),
        param_specs=PARAM_SPECS.get("rsi_reversion", {}),
        card=CARDS.get("rsi_reversion")
    ))
    # momentum_12_1
    register(StrategyDef(
        name="momentum_12_1",
        func=lambda prices, **kwargs: momentum_positions(prices["close"], **kwargs),
        param_specs=PARAM_SPECS.get("momentum_12_1", {}),
        card=CARDS.get("momentum_12_1")
    ))
    # bollinger_breakout
    register(StrategyDef(
        name="bollinger_breakout",
        func=lambda prices, **kwargs: bollinger_breakout_positions(prices["close"], **kwargs),
        param_specs=PARAM_SPECS.get(
            "bollinger_breakout", {}),
        card=CARDS.get("bollinger_breakout")
    ))
    # macd
    register(StrategyDef(
        name="macd",
        func=lambda prices, **kwargs: macd_positions(prices["close"], **kwargs),
        param_specs=PARAM_SPECS.get("macd", {}),
        card=CARDS.get("macd")
    ))
    # kural (özel strateji)
    register(StrategyDef(
        name="kural",
        func=lambda prices, entry, exit, **kwargs: rule_positions(prices, entry, exit),
        param_specs={},
        card=None
    ))


try:
    _register_builtins()
except ValueError:
    pass
