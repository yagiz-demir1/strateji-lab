"""Strateji kayıt sistemi ve eklentiler (G-047).

Pozisyon üreten her strateji tek bir arayüzle kaydedilir: func(prices: DataFrame, **params) → her gün
−1 ile 1 arası pozisyon (Series). Yerleşik stratejiler builtin.py'de, eklentiler plugins/ klasöründe
kaydedilir; yeni strateji eklemek için çekirdek dosyalarına dokunmak gerekmez (YOL_HARITASI.md ilke 2).
"""

import importlib
import pkgutil
from collections.abc import Callable
from dataclasses import dataclass, field

import pandas as pd


@dataclass
class StrategyDef:
    """Kayıtlı bir stratejinin tanımı: adı, fonksiyonu, parametre tanımları (G-038 biçimi) ve kartı (G-029)."""

    name: str
    func: Callable[..., pd.Series]
    param_specs: dict = field(default_factory=dict)
    card: object | None = None


_REGISTRY: dict[str, StrategyDef] = {}


def register(defn: StrategyDef) -> StrategyDef:
    """Stratejiyi kaydeder; aynı ad ikinci kez kaydedilirse ValueError."""
    if defn.name in _REGISTRY:
        raise ValueError(f"Bu adla kayıtlı bir strateji zaten var: {defn.name}")
    _REGISTRY[defn.name] = defn
    return defn


def get(name: str) -> StrategyDef:
    """Kayıtlı stratejiyi döndürür; yoksa ValueError."""
    if name not in _REGISTRY:
        raise ValueError(f"Bilinmeyen strateji: {name}. Kayıtlı: {', '.join(names())}")
    return _REGISTRY[name]


def names() -> list[str]:
    """Kayıtlı strateji adları (kayıt sırasıyla)."""
    return list(_REGISTRY)


def load_plugins(package: str = "stratlab.strategies.plugins") -> list[str]:
    """Verilen paketteki her modülü içe aktarır; modüller içe aktarılınca kendini register ile kaydeder.

    Aynı modül ikinci kez içe aktarılmaz (Python önbelleği), bu yüzden fonksiyon tekrar çağrılabilir.
    Döner: yüklenen modül adları.
    """
    pkg = importlib.import_module(package)
    loaded = []
    for info in pkgutil.iter_modules(pkg.__path__):
        importlib.import_module(f"{package}.{info.name}")
        loaded.append(info.name)
    return loaded
