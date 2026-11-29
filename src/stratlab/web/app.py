"""Web uygulamasının arka ucu (G-074).

Yeni arayüz (tarayıcıda çalışan sayfa, `static/`) veriyi buradan JSON olarak alır:
- `GET /api/symbols`: sembol listesi (`veri/semboller.csv`).
- `GET /api/candles?symbol=…&timeframe=…`: depodaki mumlar. Sembol depoda yoksa önce indirilir.
- `GET /`: ön yüz.

Çekirdek (veri, göstergeler, motor) burada tekrar yazılmaz; sadece çağrılır.
"""

import mimetypes
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from stratlab.data.store import read_prices, update_store
from stratlab.data.symbols import get_symbol, load_symbols

STATIC_DIR = Path(__file__).resolve().parent / "static"

# Depoda olan zaman dilimleri. Saatlikler G-076'dan (saatlik veri) sonra açılır.
DAILY_TIMEFRAMES = ("1d", "1w", "1mo")
HOURLY_TIMEFRAMES = ("1h", "2h", "4h")
# Depoda olmayan bir sembol istendiğinde bu tarihten bugüne kadarki günlük veri indirilir.
HISTORY_START = "2000-01-01"

SYMBOL_FIELDS = ("symbol", "name", "group", "exchange", "currency", "asset_class", "sector", "indices")

# Windows'ta kayıt defteri .js dosyalarını "text/plain" yapabiliyor; tarayıcı o zaman JavaScript
# modüllerini yüklemez ve sayfa boş kalır. Türü burada sabitliyoruz.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("text/css", ".css")


def candles_to_json(df: pd.DataFrame) -> list[dict]:
    """OHLCV tablosunu grafiğin beklediği listeye çevirir: [{time, open, high, low, close, volume}].

    `time` UNIX saniyesidir (UTC). Saat dilimi olmayan tarihler (günlük veri) UTC gece yarısı sayılır.
    Kapanışı boş satırlar atlanır; boş hacim 0 olur.
    """
    if df.empty:
        return []
    index = pd.DatetimeIndex(df.index)
    index = index.tz_localize("UTC") if index.tz is None else index.tz_convert("UTC")
    # asi8 indeksin birimine bağlı (pandas 3'te ns olmayabilir); farkı saniyeye bölmek her birimde doğru.
    seconds = (index - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(seconds=1)
    rows = []
    for time, (_, row) in zip(seconds, df.iterrows()):
        if pd.isna(row["close"]):
            continue
        volume = row.get("volume", 0.0)
        rows.append({
            "time": int(time),
            "open": float(row["open"]),
            "high": float(row["high"]),
            "low": float(row["low"]),
            "close": float(row["close"]),
            "volume": 0.0 if pd.isna(volume) else float(volume),
        })
    return rows


def create_app(source=None, store_root=None) -> FastAPI:
    """Uygulamayı kurar.

    source: fiyat kaynağı (`load_prices` biçiminde); testler sahte kaynak verir, yoksa yfinance.
    store_root: veri deposu klasörü; yoksa `STRATLAB_DEPO_DIR` ya da `.cache/depo`.
    """
    app = FastAPI(title="strateji-lab", docs_url=None, redoc_url=None, openapi_url=None)

    def read_or_download(symbol: str, timeframe: str) -> pd.DataFrame:
        try:
            return read_prices(symbol, timeframe=timeframe, root=store_root)
        except FileNotFoundError:
            pass
        end = (datetime.now(UTC).date() + timedelta(days=1)).isoformat()  # [start, end): bugün dahil
        result = update_store([symbol], HISTORY_START, end, source=source, root=store_root)
        if symbol in result["hatalar"]:
            raise HTTPException(502, f"{symbol} için veri alınamadı: {result['hatalar'][symbol]}")
        return read_prices(symbol, timeframe=timeframe, root=store_root)

    @app.get("/api/symbols")
    def symbols() -> list[dict]:
        records = load_symbols().to_dict("records")
        return [{field: row[field] for field in SYMBOL_FIELDS} for row in records]

    @app.get("/api/candles")
    def candles(symbol: str = Query(...), timeframe: str = Query("1d")) -> dict:
        try:
            info = get_symbol(symbol)
        except KeyError:
            raise HTTPException(404, f"Bilinmeyen sembol: {symbol}") from None
        if timeframe in HOURLY_TIMEFRAMES:
            raise HTTPException(400, "Saatlik mumlar (1s, 2s, 4s) henüz yok; saatlik veri görevi (G-076) bekleniyor.")
        if timeframe not in DAILY_TIMEFRAMES:
            raise HTTPException(400, f"Bilinmeyen zaman dilimi: {timeframe!r}. Geçerli: {', '.join(DAILY_TIMEFRAMES)}")
        df = read_or_download(symbol, timeframe)
        return {
            "symbol": symbol,
            "name": info["name"],
            "currency": info["currency"],
            "timeframe": timeframe,
            "candles": candles_to_json(df),
        }

    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html")

    return app
