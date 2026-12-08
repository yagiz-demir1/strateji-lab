"""Piyasa özeti API'si (06.12; hesaplar `vela.data.market_summary`, G-134).

- `GET /api/market-summary?group=endeksler|doviz|emtia|tahvil`: gruptaki her sembolün son kapanışı, dönem değişimleri
  (1g, 1h, 1a, 3a, ybb, 1y) ve son 90 günün küçük grafiği. Bir sembolün verisi alınamazsa o satır `error` ile
  döner; diğerleri etkilenmez. Veri grafiğin deposundan (gecikmeli günlük); satırlar 5 dakika önbellekte.
- `GET /api/market-summary/rates`: TRY, USD ve EUR politika faizi: oran, hangi günden beri, bir önceki karar.
"""

import threading
import time
from typing import Callable

import pandas as pd
from fastapi import FastAPI, HTTPException, Query

from vela.data.market_summary import period_changes, rate_summary, sparkline
from vela.data.rates import load_rates
from vela.data.symbols import select_symbols, get_symbol

GROUPS = {"endeksler": "Endeksler", "doviz": "Döviz", "emtia": "Emtia", "tahvil": "Tahvil getirileri"}
CURRENCIES = {"TRY": "Türkiye (TCMB)", "USD": "ABD (Fed)", "EUR": "Euro bölgesi (ECB)"}
CACHE_SECONDS = 300


def summary_row(symbol: str, prices: pd.DataFrame) -> dict:
    info = get_symbol(symbol)
    # Tahvil getirisi yüzde cinsinden bir seridir: değişimi oran değil puan olarak verilir (07.12).
    points = info["asset_class"] == "tahvil"
    row = {"symbol": symbol, "name": info["name"], "currency": info["currency"], "unit": "puan" if points else "oran"}
    if prices.empty:
        return {**row, "error": "Veri yok."}
    close = prices["close"]
    return {**row, **period_changes(close, points=points), "spark": [value for _, value in sparkline(close)]}


def register_market_routes(app: FastAPI, *, read_daily: Callable[[str], pd.DataFrame],
                           prefetch: Callable[[list[str]], None] = lambda symbols: None) -> None:
    cache: dict[str, tuple[float, dict]] = {}
    guard = threading.Lock()

    @app.get("/api/market-summary/rates")
    def market_rates() -> list[dict]:
        rows = []
        for currency, title in CURRENCIES.items():
            try:
                summary = rate_summary(load_rates(currency))
            except ValueError as exc:
                rows.append({"currency": currency, "title": title, "error": str(exc)})
                continue
            rows.append({"currency": currency, "title": title, **(summary or {"rate": None})})
        return rows

    @app.get("/api/market-summary")
    def market_summary(group: str = Query(...)) -> dict:  # async değil: indirme bekletmesin
        if group not in GROUPS:
            raise HTTPException(400, f"Bilinmeyen grup: {group}. Geçerli: {', '.join(GROUPS)}")
        rows = []
        symbols = select_symbols(group=group)
        with guard:
            due = [s for s in symbols if not (s in cache and time.monotonic() - cache[s][0] < CACHE_SECONDS)]
        prefetch(due)  # eskimiş semboller aynı anda indirilir (08.12)
        for symbol in symbols:
            with guard:
                cached = cache.get(symbol)
            if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
                rows.append(cached[1])
                continue
            try:
                row = summary_row(symbol, read_daily(symbol))
            except Exception as exc:  # indirilemeyen sembol sayfayı bozmasın
                detail = getattr(exc, "detail", None) or str(exc)
                rows.append({"symbol": symbol, "name": get_symbol(symbol)["name"],
                             "error": f"Veri alınamadı: {detail}"})
                continue
            if "error" not in row:
                with guard:
                    cache[symbol] = (time.monotonic(), row)
            rows.append(row)
        return {"group": group, "title": GROUPS[group], "rows": rows}
