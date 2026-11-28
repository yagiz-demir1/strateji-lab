"""Strateji kombinasyonları ve filtreleme modülü (G-048)."""

import pandas as pd

from stratlab.strategies.registry import StrategyDef, get, register


def combine_positions(
    positions: list[pd.Series],
    method: str,
    weights: list[float] | None = None,
) -> pd.Series:
    """Birden çok stratejinin pozisyon serilerini belirtilen yönteme göre birleştirir.

    Yöntemler: 'average', 'weighted', 'vote', 'all', 'any'.
    """
    if not positions:
        raise ValueError("Birleştirilecek pozisyon listesi boş olamaz.")

    # İndeksleri hizala; sütunlar sıra numarasıyla adlandırılır (aynı adlı seriler çakışmasın).
    df = pd.concat(list(positions), axis=1, keys=range(len(positions)))
    df = df.fillna(0.0).astype(float)

    if method == "average":
        return df.mean(axis=1)

    elif method == "weighted":
        if weights is None:
            w = [1.0 / len(positions)] * len(positions)
        else:
            if any(val < 0 for val in weights):
                raise ValueError("Ağırlıklar negatif olamaz.")
            total_w = sum(weights)
            if total_w == 0:
                raise ValueError("Ağırlıklar toplamı sıfır olamaz.")
            w = [float(val) / total_w for val in weights]

        if len(w) != len(positions):
            raise ValueError("Ağırlık sayısı pozisyon sayısı ile aynı olmalıdır.")

        # Ağırlıklı ortalama
        return pd.Series(df.to_numpy() @ w, index=df.index)

    elif method == "vote":
        # Üyelerin yarısından fazlası > 0 ise 1, yarısından fazlası < 0 ise -1, değilse 0
        n = len(positions)
        threshold = n / 2.0
        above = (df > 0).sum(axis=1)
        below = (df < 0).sum(axis=1)
        
        res = pd.Series(0, index=df.index)
        res[above > threshold] = 1
        res[below > threshold] = -1
        return res.astype(float)

    elif method == "all":
        # Hepsi > 0 ise 1, hepsi < 0 ise -1, değilse 0
        n = len(positions)
        all_pos = (df > 0).sum(axis=1) == n
        all_neg = (df < 0).sum(axis=1) == n
        
        res = pd.Series(0, index=df.index)
        res[all_pos] = 1
        res[all_neg] = -1
        return res.astype(float)

    elif method == "any":
        # Herhangi biri > 0 ise 1, değilse 0
        any_pos = (df > 0).any(axis=1)
        res = pd.Series(0, index=df.index)
        res[any_pos] = 1
        return res.astype(float)

    else:
        raise ValueError(f"Bilinmeyen kombinasyon yöntemi: {method}")


def filter_positions(base: pd.Series, gate: pd.Series) -> pd.Series:
    """Temel pozisyonları bir filtre (gate) koşuluyla süzer.

    gate > 0 olan günlerde base pozisyonu korunur, diğer günlerde 0 olur.
    """
    aligned_base, aligned_gate = base.align(gate, join="left", fill_value=0.0)
    filtered = aligned_base.copy()
    filtered[aligned_gate <= 0] = 0.0
    return filtered


def _combination_strategy(prices: pd.DataFrame, method: str = "average", members: list[dict] | None = None, weights: list[float] | None = None, gate: dict | None = None) -> pd.Series:
    """Kayıt sistemine kayıtlı kombinasyon stratejisi (iç içe kurulabilir)."""
    if members is None:
        members = []

    member_positions = []
    for m in members:
        name = m["name"]
        params = m.get("params", {})
        pos = get(name).func(prices, **params)  # bilinmeyen ad → ValueError (registry.get)
        member_positions.append(pos)

    combined = combine_positions(member_positions, method=method, weights=weights)

    if gate is not None:
        gate_name = gate["name"]
        gate_params = gate.get("params", {})
        gate_pos = get(gate_name).func(prices, **gate_params)
        combined = filter_positions(combined, gate_pos)

    return combined


# Stratejiyi kayıt sistemine kaydet
register(StrategyDef(
    "kombinasyon",
    _combination_strategy,
    {"method": {"type": "select", "options": ["average", "weighted", "vote", "all", "any"], "default": "average"}},
    None,
))
