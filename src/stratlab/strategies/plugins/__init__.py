"""Strateji eklentileri (G-047).

Bu klasöre eklenen her modül load_plugins() ile içe aktarılır ve kendini kaydeder. Örnek:

    from stratlab.strategies.registry import StrategyDef, register

    def my_positions(prices, window=20):
        return (prices["close"] > prices["close"].rolling(window).mean()).astype(int)

    register(StrategyDef("benim_stratejim", my_positions,
                         {"window": {"type": "int", "min": 2, "max": 400, "step": 1, "default": 20}}))
"""
