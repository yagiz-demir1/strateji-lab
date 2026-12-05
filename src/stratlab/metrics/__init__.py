"""Performans metrikleri modülü."""

import math

from stratlab.metrics.basic import (
    total_return,
    annual_return,
    annual_volatility,
    sharpe,
    max_drawdown,
)
from stratlab.metrics.trades import trade_count, hit_rate

# Sermaye eğrisinin standart beş metriği ve ekranda/raporda Türkçe adları (sıra: tablo sırası).
METRIC_LABELS = {
    "total_return": "Toplam Getiri",
    "annual_return": "Yıllık Getiri",
    "annual_volatility": "Yıllık Volatilite",
    "sharpe": "Sharpe Oranı",
    "max_drawdown": "En Büyük Düşüş",
}


def equity_metrics(equity, cash_returns=None) -> dict[str, float]:
    """Sermaye eğrisinin standart beş metriği (anahtarlar METRIC_LABELS'taki gibi İngilizce).

    cash_returns verilirse Sharpe nakit getirisine göre fazla getiriyle hesaplanır (G-052).
    """
    return {
        "total_return": total_return(equity),
        "annual_return": annual_return(equity),
        "annual_volatility": annual_volatility(equity),
        "sharpe": sharpe(equity, cash_returns=cash_returns),
        "max_drawdown": max_drawdown(equity),
    }


def finite_or_none(value) -> float | None:
    """JSON'a yazılabilen sayı: NaN, sonsuz ve sayı olmayan değer → None (null). Tek kopya burada (G-109)."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


__all__ = [
    "total_return",
    "annual_return",
    "annual_volatility",
    "sharpe",
    "max_drawdown",
    "trade_count",
    "hit_rate",
    "METRIC_LABELS",
    "equity_metrics",
    "finite_or_none",
]
