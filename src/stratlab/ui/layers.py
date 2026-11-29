"""Grafik gösterge katmanları üretme modülü (G-066)."""

import pandas as pd
from stratlab.indicators import registry as indicator_registry
from stratlab.indicators.formula import evaluate as compute_formula


def _format_label(name: str, params: dict) -> str:
    """Gösterge adı ve parametrelerinden okunabilir etiket üretir (ör. EMA(20))."""
    name_str = name.upper()
    if not params:
        return name_str
    param_strs = [str(v) for v in params.values()]
    return f"{name_str}({', '.join(param_strs)})"


def indicator_layers(
    prices: pd.DataFrame, selections: list[dict]
) -> tuple[dict[str, pd.Series], list[dict]]:
    """Seçilen göstergeleri ve formülleri hesaplayıp üst grafik (overlays) ve panel katmanlarına ayırır.

    selections öğeleri dict yapısındadır:
    - {"name": "ema", "params": {"window": 20}, "display": "fiyat"}
    - {"formula": "rsi(close, 14)", "display": "panel", "levels": [30, 70]}
    """
    overlays: dict[str, pd.Series] = {}
    panels: list[dict] = []

    for item in selections:
        display = item.get("display")

        if "formula" in item:
            formula_str = item["formula"]
            label = item.get("label") or item.get("name") or formula_str
            result = compute_formula(formula_str, prices)

            levels_raw = item.get("levels", [])
            lines = []
            for lv in levels_raw:
                if isinstance(lv, (int, float)):
                    lines.append((str(lv), float(lv), "red"))
                elif isinstance(lv, (list, tuple)):
                    lbl = str(lv[0])
                    val = float(lv[0])
                    color = lv[1] if len(lv) > 1 else "red"
                    lines.append((lbl, val, color))
                elif isinstance(lv, dict):
                    lbl = str(lv.get("label", lv.get("value")))
                    val = float(lv["value"])
                    color = lv.get("color", "red")
                    lines.append((lbl, val, color))

            target_display = display or "panel"
            if target_display == "fiyat":
                if isinstance(result, pd.Series):
                    overlays[label] = result
                elif isinstance(result, pd.DataFrame):
                    for col in result.columns:
                        overlays[f"{label} {col}"] = result[col]
            else:
                if isinstance(result, pd.Series):
                    panel_dict = {"name": label, "series": result}
                    if lines:
                        panel_dict["lines"] = lines
                    panels.append(panel_dict)
                elif isinstance(result, pd.DataFrame):
                    traces = []
                    hist = None
                    for col in result.columns:
                        if col == "hist":
                            hist = result[col]
                        else:
                            traces.append({"name": col, "series": result[col]})
                    panel_dict = {"name": label, "traces": traces}
                    if hist is not None:
                        panel_dict["histogram"] = hist
                    if lines:
                        panel_dict["lines"] = lines
                    panels.append(panel_dict)

        elif "name" in item:
            name = item["name"]
            params = item.get("params", {})
            label = item.get("label") or _format_label(name, params)

            defn = None
            try:
                defn = indicator_registry.get(name)
            except Exception:
                pass

            levels_raw = item.get("levels")
            if levels_raw is None and defn and getattr(defn, "levels", None):
                levels_raw = defn.levels
            elif levels_raw is None:
                levels_raw = []

            lines = []
            for lv in levels_raw:
                if isinstance(lv, (int, float)):
                    lines.append((str(lv), float(lv), "red"))
                elif isinstance(lv, (list, tuple)):
                    lbl = str(lv[0])
                    val = float(lv[0])
                    color = lv[1] if len(lv) > 1 else "red"
                    lines.append((lbl, val, color))
                elif isinstance(lv, dict):
                    lbl = str(lv.get("label", lv.get("value")))
                    val = float(lv["value"])
                    color = lv.get("color", "red")
                    lines.append((lbl, val, color))

            computed = indicator_registry.compute(name, prices, **params)

            if display is None:
                if defn and getattr(defn, "display", None):
                    target_display = defn.display
                elif name.lower() in ["rsi", "macd", "stochastic", "atr", "obv", "adx", "cci", "roc", "mfi", "williams_r"]:
                    target_display = "panel"
                else:
                    target_display = "fiyat"
            else:
                target_display = display

            is_single = isinstance(computed, pd.Series) or (
                isinstance(computed, pd.DataFrame) and len(computed.columns) == 1
            )

            if target_display == "fiyat":
                if is_single:
                    series = computed if isinstance(computed, pd.Series) else computed.iloc[:, 0]
                    overlays[label] = series
                elif isinstance(computed, pd.DataFrame):
                    for col in computed.columns:
                        col_lbl = label if col.lower() == name.lower() else f"{label} {col}"
                        overlays[col_lbl] = computed[col]
            else:
                if is_single:
                    series = computed if isinstance(computed, pd.Series) else computed.iloc[:, 0]
                    panel_dict = {"name": label, "series": series}
                    if lines:
                        panel_dict["lines"] = lines
                    panels.append(panel_dict)
                elif isinstance(computed, pd.DataFrame):
                    traces = []
                    hist = None
                    for col in computed.columns:
                        if col == "hist":
                            hist = computed[col]
                        else:
                            col_lbl = label if col.lower() == name.lower() else f"{label} {col}"
                            traces.append({"name": col_lbl, "series": computed[col]})
                    panel_dict = {"name": label, "traces": traces}
                    if hist is not None:
                        panel_dict["histogram"] = hist
                    if lines:
                        panel_dict["lines"] = lines
                    panels.append(panel_dict)

    return overlays, panels
