"""Grafik gösterge katmanları (G-066).

`indicator_layers` kayıttaki göstergeleri (G-064) ve formülleri (G-065) hesaplayıp G-036/G-043 grafiklerinin
beklediği biçime çevirir: üst grafik için ad → Series sözlüğü (overlays) ve alt paneller listesi (panels).
`price_chart` ve `chart_payload` değiştirilmeden kullanılır.
"""

import pandas as pd

from stratlab.indicators import registry as indicator_registry
from stratlab.indicators.formula import evaluate as evaluate_formula

LEVEL_COLOR = "#787b86"


def _format_label(name: str, params: dict) -> str:
    """Parametreli etiket: EMA(20), MACD(12, 26, 9); parametresiz göstergede sadece ad (OBV)."""
    return f"{name.upper()}({', '.join(f'{v:g}' if isinstance(v, float) else str(v) for v in params.values())})" \
        if params else name.upper()


def _level_lines(levels) -> list[tuple[str, float, str]]:
    """Yatay çizgiler: sayı listesi ya da (değer, renk) çiftleri → G-037 panel "lines" biçimi."""
    lines = []
    for level in levels or ():
        value, color = (level[0], level[1] if len(level) > 1 else LEVEL_COLOR) \
            if isinstance(level, (list, tuple)) else (level, LEVEL_COLOR)
        lines.append((f"{float(value):g}", float(value), color))
    return lines


def _add(overlays: dict, panels: list, label: str, frame: pd.DataFrame, display: str, levels,
         main_column: str | None = None) -> None:
    """Hesaplanan çıktıları üst grafiğe ya da tek bir panele ekler.

    Çok sütunlu çıktıda sütun adı etikete eklenir (MACD(12, 26, 9) signal); göstergenin adını taşıyan ana sütun
    sadece etiketle yazılır. "hist" sütunu panelde histogram olur (MACD).
    """
    def column_label(col: str) -> str:
        return label if len(frame.columns) == 1 or col == main_column else f"{label} {col}"

    if display == "fiyat":
        for col in frame.columns:
            overlays[column_label(col)] = frame[col]
        return
    if display != "panel":
        raise ValueError(f"display 'fiyat' ya da 'panel' olmalı: {display!r}")
    lines = _level_lines(levels)
    if len(frame.columns) == 1:
        panel = {"name": label, "series": frame.iloc[:, 0]}
    else:
        panel = {"name": label,
                 "traces": [{"name": column_label(c), "series": frame[c]} for c in frame.columns if c != "hist"]}
        if "hist" in frame.columns:
            panel["histogram"] = frame["hist"]
    if lines:
        panel["lines"] = lines
    panels.append(panel)


def indicator_layers(prices: pd.DataFrame, selections: list[dict]) -> tuple[dict[str, pd.Series], list[dict]]:
    """Seçilen göstergeleri ve formülleri hesaplayıp üst grafik (overlays) ve panel (panels) katmanlarına ayırır.

    selections öğeleri:
    - {"name": "ema", "params": {"window": 20}} — konum ve seviyeler kayıttan; "display"/"levels" ile değiştirilebilir.
      Verilmeyen parametreler varsayılanla doldurulur ve etikete yazılır.
    - {"formula": "rsi(close, 14)", "display": "panel", "levels": [30, 70], "label": "..."} — varsayılan konum panel.
    Bilinmeyen gösterge ya da hatalı formül → ValueError.
    """
    overlays: dict[str, pd.Series] = {}
    panels: list[dict] = []
    for item in selections:
        if "formula" in item:
            result = evaluate_formula(item["formula"], prices)
            label = item.get("label") or item["formula"]
            _add(overlays, panels, label, result.astype(float).to_frame(label),
                 item.get("display", "panel"), item.get("levels"))
        elif "name" in item:
            defn = indicator_registry.get(item["name"])
            params = {key: spec["default"] for key, spec in defn.param_specs.items()} | item.get("params", {})
            frame = indicator_registry.compute(defn.name, prices, **params)
            label = item.get("label") or _format_label(defn.name, params)
            _add(overlays, panels, label, frame, item.get("display", defn.display),
                 item.get("levels", defn.levels), main_column=defn.name)
        else:
            raise ValueError(f"Seçim 'name' ya da 'formula' içermeli: {item!r}")
    return overlays, panels
