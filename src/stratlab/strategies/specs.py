"""Stratejilerin parametre tanımları: tür, aralık, adım ve varsayılan (G-038, G-047).

Başka modül içe aktarmaz; kayıt sistemi (registry/builtin) ve arayüz (ui/params) bu sözlüğü kullanır.
"""

PARAM_SPECS = {
    "ma_crossover": {
        "fast": {"type": "int", "min": 1, "max": 500, "step": 1, "default": 50},
        "slow": {"type": "int", "min": 1, "max": 1000, "step": 1, "default": 200},
        "ma_type": {"type": "select", "options": ["sma", "ema"], "default": "sma"},
    },
    "rsi_reversion": {
        "window": {"type": "int", "min": 2, "max": 200, "step": 1, "default": 14},
        "low": {"type": "float", "min": 0.0, "max": 100.0, "step": 1.0, "default": 30.0},
        "high": {"type": "float", "min": 0.0, "max": 100.0, "step": 1.0, "default": 70.0},
    },
    "momentum_12_1": {
        "lookback": {"type": "int", "min": 10, "max": 1000, "step": 1, "default": 252},
        "skip": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 21},
    },
    "bollinger_breakout": {
        "window": {"type": "int", "min": 2, "max": 200, "step": 1, "default": 20},
        "k": {"type": "float", "min": 0.1, "max": 5.0, "step": 0.1, "default": 2.0},
    },
    "macd": {
        "fast": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 12},
        "slow": {"type": "int", "min": 1, "max": 500, "step": 1, "default": 26},
        "signal": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 9},
    },
}
