"""Kart tabanlı stratejilerin yüklenmesi ve yönetimi (G-072)."""
import json
import os
from pathlib import Path
import pandas as pd
from stratlab.strategies import registry
from stratlab.strategies.cards import StrategyCard
from stratlab.strategies.registry import StrategyDef, register, get as get_strategy

def load_card_strategies(directory=None) -> list[str]:
    """Kart klasöründeki stratejileri 'kart:ad' adıyla sisteme yükler."""
    if directory is None:
        directory = os.environ.get("STRATLAB_STRATEJI_DIR", "veri/stratejiler")
    path = Path(directory)
    if not path.exists():
        return []

    try:
        formula_strat = get_strategy("formul")
    except ValueError:
        import stratlab.strategies.builtin
        formula_strat = get_strategy("formul")

    loaded = []
    for file in sorted(path.glob("*.json")):
        try:
            card_data = json.loads(file.read_text(encoding="utf-8"))
        except Exception as e:
            raise ValueError(f"Kart dosyası okunamadı ({file.name}): {e}")

        name = card_data.get("name")
        if not name:
            raise ValueError(f"Kart isimsiz ({file.name})")

        reg_name = f"kart:{name}"
        giris = card_data.get("giris")
        cikis = card_data.get("cikis")
        yon = card_data.get("yon")
        hypothesis = card_data.get("hypothesis", "atölye")

        if not all([giris, cikis, yon]):
            raise ValueError(f"Kart eksik ({file.name}): giris, cikis ve yon zorunlu.")
        if yon not in ("uzun", "kisa"):
            raise ValueError(f"Geçersiz yon ({file.name}): {yon}")

        if reg_name in registry._REGISTRY:
            existing = registry._REGISTRY[reg_name]
            is_same = (getattr(existing.card, "rules", []) == [giris, cikis, yon] and
                       getattr(existing.card, "hypothesis", "") == hypothesis)
            if not is_same:
                raise ValueError(f"Aynı adla farklı bir kart zaten kayıtlı: {reg_name} (dosya: {file.name})")
            continue

        def make_card_func(g, c, y):
            def card_func(prices, **params):
                return formula_strat.func(prices, giris=g, cikis=c, yon=y)
            return card_func

        new_card = StrategyCard(
            name=name,
            title=name,
            source="atölye",
            hypothesis=hypothesis,
            rules=[giris, cikis, yon],
            params={},
            added="atölye"
        )

        new_defn = StrategyDef(
            name=reg_name,
            func=make_card_func(giris, cikis, yon),
            param_specs={},
            card=new_card
        )

        try:
            fake_df = pd.DataFrame({"close": [10.0, 11.0]}, index=pd.date_range("2020-01-01", periods=2))
            new_defn.func(fake_df)
        except Exception as e:
            raise ValueError(f"Hatalı formül ({file.name}): {e}")

        register(new_defn)
        loaded.append(reg_name)
    return loaded

def runnable_strategies() -> list[str]:
    """Parametre gerektirmeden çalışabilen bütün kayıtlı stratejileri döndürür."""
    fake_df = pd.DataFrame({
        "open": [10.0] * 5, "high": [10.0] * 5, "low": [10.0] * 5, "close": [10.0] * 5, "volume": [1000.0] * 5
    }, index=pd.date_range("2020-01-01", periods=5))
    
    runnable = []
    for name in registry.names():
        try:
            defn = get_strategy(name)
            defn.func(fake_df)
            runnable.append(name)
        except Exception:
            continue
    return runnable
