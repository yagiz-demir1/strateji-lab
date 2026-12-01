"""Atölye kartlarını strateji olarak kaydetme ve parametresiz çalışabilen stratejileri bulma (G-072).

Kartlar `veri/stratejiler/*.json` (G-070; `STRATLAB_STRATEJI_DIR` ile değişir) dosyalarıdır. Her kart `kart:{ad}` adıyla
kayıt sistemine eklenir; fonksiyonu `formul` stratejisidir (G-069), kartın giriş/çıkış formülleri ve yönüyle.
"""

import json
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from stratlab.strategies import registry
from stratlab.strategies.cards import StrategyCard
from stratlab.strategies.registry import StrategyDef, register

DEFAULT_DIR = "veri/stratejiler"


@lru_cache(maxsize=1)
def _sample_prices() -> pd.DataFrame:
    """300 iş günlük sahte OHLCV tablosu (sabit tohumlu rastgele yürüyüş): stratejileri ve formülleri denemek için."""
    rng = np.random.default_rng(72)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, 300)))
    index = pd.bdate_range("2020-01-01", periods=300)
    return pd.DataFrame({"open": close, "high": close * 1.01, "low": close * 0.99, "close": close,
                         "volume": rng.integers(1_000, 10_000, 300).astype(float)}, index=index)


def _formula_strategy():
    try:
        return registry.get("formul")
    except ValueError:  # yerleşik stratejiler henüz yüklenmediyse
        import stratlab.strategies.builtin  # noqa: F401
        return registry.get("formul")


def _card_function(formula, giris: str, cikis: str, yon: str):
    def card_func(prices, **params):
        return formula.func(prices, giris=giris, cikis=cikis, yon=yon)
    return card_func


def load_card_strategies(directory=None) -> list[str]:
    """Kart klasöründeki her kartı `kart:{ad}` adıyla kayıt sistemine ekler; eklenen adları döndürür.

    Aynı karttan gelen (aynı formüller ve yön) kayıt zaten varsa atlanır. Aynı adla farklı kart, hatalı formül ya da
    `yon` `uzun`/`kisa` dışında → ValueError (mesajda dosya adı). Karar kayda bakılarak verilir.
    """
    path = Path(directory or os.environ.get("STRATLAB_STRATEJI_DIR", DEFAULT_DIR))
    if not path.is_dir():
        return []
    formula = _formula_strategy()
    loaded = []
    for file in sorted(path.glob("*.json")):
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Kart dosyası okunamadı ({file.name}): {exc}") from exc
        name, giris, cikis, yon = (data.get(key) for key in ("name", "giris", "cikis", "yon"))
        if not name or not giris or not cikis:
            raise ValueError(f"Kartta name, giris ve cikis zorunlu ({file.name}).")
        if yon not in ("uzun", "kisa"):
            raise ValueError(f"Kartın yönü 'uzun' ya da 'kisa' olmalı ({file.name}): {yon!r}")
        definition = {"giris": giris, "cikis": cikis, "yon": yon}

        reg_name = f"kart:{name}"
        if reg_name in registry.names():
            if registry.get(reg_name).card.params != definition:
                raise ValueError(f"Aynı adla farklı bir kart zaten kayıtlı: {reg_name} ({file.name})")
            continue

        func = _card_function(formula, giris, cikis, yon)
        try:
            func(_sample_prices())
        except Exception as exc:
            raise ValueError(f"Kartın formülü hatalı ({file.name}): {exc}") from exc

        card = StrategyCard(name=reg_name, title=name, source="atölye", hypothesis=data.get("hypothesis") or "",
                            rules=[giris, cikis], params=definition, added="atölye")
        register(StrategyDef(name=reg_name, func=func, param_specs={}, card=card))
        loaded.append(reg_name)
    return loaded


def runnable_strategies() -> list[str]:
    """Parametre verilmeden çalışabilen kayıtlı stratejiler, kayıt sırasıyla.

    Karar denemeyle verilir: strateji parametresiz olarak 300 iş günlük sahte tabloda çağrılır, hata verirse dışarıda
    kalır (`kural`, `formul` zorunlu parametre ister; `kombinasyon` boş üye listesiyle hata verir).
    """
    runnable = []
    for name in registry.names():
        try:
            registry.get(name).func(_sample_prices().copy())
        except Exception:
            continue
        runnable.append(name)
    return runnable
