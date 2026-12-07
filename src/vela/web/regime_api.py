"""Piyasa rejimi uçları (07.12): grafikteki yükseliş / düşüş / yatay bölgeleri ve tek testte rejime göre sonuç.

Hesap `vela.metrics.regime`'de; burada sadece günlük mumlar okunup ekranın beklediği biçime çevrilir.
"""

import pandas as pd
from fastapi import HTTPException, Query

from vela.data.symbols import get_symbol
from vela.metrics import finite_or_none
from vela.metrics.regime import METHOD_TEXT, NAMES, ORDER, current_regime, market_regime, regime_breakdown, regime_segments


def regime_summary(regimes: pd.Series) -> list[dict]:
    """Her rejimde geçen gün sayısı ve payı (rejimli günler üzerinden)."""
    valid = regimes.dropna()
    total = len(valid)
    return [{"regime": regime, "name": NAMES[regime], "days": int((valid == regime).sum()),
             "share": float((valid == regime).sum() / total) if total else 0.0} for regime in ORDER]


def strategy_regimes(close: pd.Series, equity: pd.Series, benchmark: pd.Series, positions: pd.Series) -> dict:
    """Tek test yanıtındaki `regimes` alanı: yöntem ve rejim başına strateji / al-tut getirisi.

    close: stratejinin gördüğü bütün yerel kapanışlar (rejim geçmişe bakarak hesaplanır, sonra dönemle hizalanır).
    """
    regimes = market_regime(close)
    rows = regime_breakdown(equity, benchmark, regimes, positions)
    for row in rows:
        for key in ("strategy_return", "benchmark_return", "in_market", "share"):
            row[key] = finite_or_none(row[key]) if row[key] is not None else None
    return {"method": METHOD_TEXT, "rows": rows}


def register_regime_routes(app, *, read_daily) -> None:
    @app.get("/api/regime")
    def regime(symbol: str = Query(...)) -> dict:  # async değil: indirme diğer istekleri bekletmesin
        """Grafikteki rejim bölgeleri: günlük kapanışlardan [{regime, start, end}] ve son günün rejimi."""
        try:
            get_symbol(symbol)
        except KeyError:
            raise HTTPException(404, f"Bilinmeyen sembol: {symbol}") from None
        prices = read_daily(symbol)
        if prices.empty:
            return {"symbol": symbol, "current": None, "segments": [], "summary": regime_summary(pd.Series(dtype=object)),
                    "method": METHOD_TEXT}
        regimes = market_regime(prices["close"])
        return {"symbol": symbol, "current": current_regime(regimes), "segments": regime_segments(regimes),
                "summary": regime_summary(regimes), "method": METHOD_TEXT}
