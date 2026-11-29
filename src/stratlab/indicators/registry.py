"""Gösterge kayıt sistemi ve eklentiler (G-064).

Bütün göstergeler tek bir kayıt sisteminde tanımlanır: adı, hesaplama fonksiyonu,
parametre tanımları, çıktı sütunları, grafik görünümü ve seviye çizgileri.
"""

import importlib
import pkgutil
from dataclasses import dataclass, field
from typing import Any, Callable

import pandas as pd


@dataclass
class IndicatorDef:
    """Kayıtlı bir göstergenin tanımı.

    func(prices: DataFrame, **params) -> DataFrame | Series
    param_specs: G-038 biçiminde parametre tanımları.
    outputs: göstergenin ürettiği sütun adları listesi.
    display: "fiyat" (fiyat grafiği üstüne) veya "panel" (alt panel).
    levels: panelde çizilecek sabit yatay seviye çizgileri.
    title: göstergenin okunaklı Türkçe başlığı.
    """

    name: str
    func: Callable[..., Any]
    param_specs: dict[str, dict[str, Any]] = field(default_factory=dict)
    outputs: list[str] = field(default_factory=list)
    display: str = "fiyat"
    levels: tuple[float, ...] = ()
    title: str = ""


_REGISTRY: dict[str, IndicatorDef] = {}


def register(defn: IndicatorDef) -> IndicatorDef:
    """Göstergeyi kaydeder; aynı ad ikinci kez kaydedilirse ValueError."""
    if defn.name in _REGISTRY:
        raise ValueError(f"Bu adla kayıtlı bir gösterge zaten var: {defn.name}")
    _REGISTRY[defn.name] = defn
    return defn


def get(name: str) -> IndicatorDef:
    """Kayıtlı göstergeyi döndürür; yoksa ValueError."""
    if name not in _REGISTRY:
        raise ValueError(f"Bilinmeyen gösterge: {name}. Kayıtlı: {', '.join(names())}")
    return _REGISTRY[name]


def names() -> list[str]:
    """Kayıtlı gösterge adları (kayıt sırasıyla)."""
    return list(_REGISTRY)


def compute(name: str, prices: pd.DataFrame, **params) -> pd.DataFrame:
    """Kayıtlı göstergeyi hesaplar; varsayılan ve sınır kontrollerini yapar."""
    defn = get(name)

    # Bilinmeyen parametre kontrolü
    for p_name in params:
        if p_name not in defn.param_specs:
            raise ValueError(f"Bilinmeyen parametre: {p_name}")

    # Varsayılan ve aralık kontrolleri
    final_params = {}
    for p_name, spec in defn.param_specs.items():
        val = params.get(p_name, spec.get("default"))
        if val is not None:
            if "min" in spec and val < spec["min"]:
                raise ValueError(f"{p_name} değeri en az {spec['min']} olmalıdır.")
            if "max" in spec and val > spec["max"]:
                raise ValueError(f"{p_name} değeri en fazla {spec['max']} olmalıdır.")
            if "options" in spec and val not in spec["options"]:
                raise ValueError(f"{p_name} için geçersiz seçenek: {val}")
        final_params[p_name] = val

    result = defn.func(prices, **final_params)

    if isinstance(result, pd.Series):
        out_name = defn.outputs[0] if defn.outputs else name
        result = result.to_frame(out_name)

    return result


def load_plugins(package: str = "stratlab.indicators.plugins") -> list[str]:
    """Verilen paketteki her modülü içe aktarır; modüller kendini register ile kaydeder.

    Döner: yüklenen modül adları.
    """
    try:
        pkg = importlib.import_module(package)
    except ModuleNotFoundError:
        return []
    loaded = []
    if hasattr(pkg, "__path__"):
        for info in pkgutil.iter_modules(pkg.__path__):
            importlib.import_module(f"{package}.{info.name}")
            loaded.append(info.name)
    return loaded


# Yerleşik göstergeleri otomatik kaydet
try:
    import stratlab.indicators.builtin  # noqa: F401
except (ImportError, ModuleNotFoundError):
    pass
