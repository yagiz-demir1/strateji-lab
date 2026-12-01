"""Web uygulamasının arka ucu (G-074, G-078, G-082, G-087, G-083).

Yeni arayüz (tarayıcıda çalışan sayfa, `static/`) veriyi buradan JSON olarak alır:
- `GET /api/symbols`: sembol listesi (`veri/semboller.csv`).
- `GET /api/candles?symbol=…&timeframe=…`: depodaki mumlar. Sembol depoda yoksa önce indirilir; depodaki
  veri eskiyse yenilenir (günlük 6 saat, saatlik 1 saat eskiyse; yenileme başarısız olursa eski veri uyarıyla verilir).
- `GET /api/indicators`: kayıtlı teknik göstergelerin listesi ve tanımları.
- `GET /api/indicator`: hesaplanmış gösterge değerleri.
- `GET /api/financials`: şirketin finansal tabloları ve temel oranları.
- `GET /api/watchlists`: hazır ve kullanıcı izleme listeleri.
- `PUT /api/watchlists/{ad}`: kullanıcı listesi kaydeder.
- `DELETE /api/watchlists/{ad}`: kullanıcı listesi siler.
- `GET /`: ön yüz.

Çekirdek (veri, göstergeler, motor) burada tekrar yazılmaz; sadece çağrılır.
"""

import math
import mimetypes
import threading
import time
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from stratlab.data.fundamentals import get_financials
import stratlab.data.intraday as intraday
from stratlab.data.store import read_prices, store_path, update_store
from stratlab.data.symbols import get_symbol, load_symbols
import stratlab.indicators.builtin  # noqa: F401  (yerleşik göstergeler kayıt sistemine eklenir)
from stratlab.indicators import registry
import stratlab.ui.watchlists as watchlists

STATIC_DIR = Path(__file__).resolve().parent / "static"

# Depoda olan zaman dilimleri.
DAILY_TIMEFRAMES = ("1d", "1w", "1mo")
HOURLY_TIMEFRAMES = ("1h", "2h", "4h")
VALID_TIMEFRAMES = DAILY_TIMEFRAMES + HOURLY_TIMEFRAMES

# Depoda olmayan bir sembol istendiğinde bu tarihten bugüne kadarki günlük veri indirilir.
HISTORY_START = "2000-01-01"
# Depodaki veri bundan eskiyse istenince yenilenir (önbellek sadece eksik günleri indirir).
# Not: gün içinde açılan mum, o günün ilk indirmesindeki hâliyle kalır; ertesi günkü yenilemede düzelir.
REFRESH_AFTER = timedelta(hours=6)
REFRESH_HOURLY_AFTER = timedelta(hours=1)

SYMBOL_FIELDS = ("symbol", "name", "group", "exchange", "currency", "asset_class", "sector", "indices")

# Windows'ta kayıt defteri .js dosyalarını "text/plain" yapabiliyor; tarayıcı o zaman JavaScript
# modüllerini yüklemez ve sayfa boş kalır. Türü burada sabitliyoruz.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("text/css", ".css")


class WatchlistUpdate(BaseModel):
    """İzleme listesi güncelleme verisi (G-083)."""
    symbols: list[str]


def today() -> date:
    """Bugünün tarihi (UTC). Testler değiştirebilsin diye ayrı fonksiyon."""
    return datetime.now(UTC).date()


def clean_candles(df: pd.DataFrame) -> pd.DataFrame:
    """Grafiğin gördüğü mumlar: UTC zaman indeksi, sıralı, tekrarsız, OHLC'si dolu, boş hacim 0.

    `/api/candles` ve göstergeler (`/api/indicator`) aynı mumları kullanır; böylece göstergenin her noktası bir
    mumun zamanına denk gelir (G-078).
    """
    prices = ["open", "high", "low", "close"]
    data = df[prices + ["volume"]].astype(float)
    index = pd.DatetimeIndex(data.index)
    index = index.tz_localize("UTC") if index.tz is None else index.tz_convert("UTC")
    data.index = index
    data = data[~data.index.duplicated(keep="last")].sort_index()
    data = data.replace([float("inf"), float("-inf")], float("nan")).dropna(subset=prices)
    data["volume"] = data["volume"].fillna(0.0)
    return data


def candles_to_json(df: pd.DataFrame) -> list[dict]:
    """OHLCV tablosunu grafiğin beklediği listeye çevirir: [{time, open, high, low, close, volume}].

    `time` UNIX saniyesidir (UTC). Saat dilimi olmayan tarihler (günlük veri) UTC gece yarısı sayılır.
    - Açılış, yüksek, düşük ya da kapanışı boş olan satırlar atlanır. Neden: NaN JSON'a yazılamaz;
      sunucu hata verirdi.
    - Boş hacim 0 olur.
    - Satırlar eskiden yeniye sıralanır; aynı zaman iki kez varsa sonuncusu kalır. Neden: grafik
      kütüphanesi sırasız ya da tekrar eden zamanda çizmeyi bırakır.
    """
    if df.empty:
        return []
    data = clean_candles(df)
    # asi8 indeksin birimine bağlı (pandas 3'te ns olmayabilir); farkı saniyeye bölmek her birimde doğru.
    seconds = (data.index - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(seconds=1)
    return [
        {"time": int(t), "open": o, "high": h, "low": low, "close": c, "volume": v}
        for t, o, h, low, c, v in zip(seconds, data["open"], data["high"], data["low"], data["close"], data["volume"])
    ]


def create_app(source=None, store_root=None, hourly_source=None, financials_source=None) -> FastAPI:
    """Uygulamayı kurar.

    source: fiyat kaynağı (`load_prices` biçiminde); testler sahte kaynak verir, yoksa yfinance.
    store_root: veri deposu klasörü; yoksa `STRATLAB_DEPO_DIR` ya da `.cache/depo`.
    hourly_source: saatlik fiyat kaynağı (`load_hourly` biçiminde); testlerde sahte kaynak verilir.
    financials_source: finansal tablo kaynağı (`get_financials` biçiminde); testlerde sahte kaynak verilir.
    """
    app = FastAPI(title="strateji-lab", docs_url=None, redoc_url=None, openapi_url=None)

    # Aynı sembol için aynı anda gelen istekler (ör. iki tıklama) birlikte indirmesin: sembol başına kilit.
    locks: dict[str, threading.Lock] = {}
    locks_guard = threading.Lock()

    def symbol_lock(symbol: str) -> threading.Lock:
        with locks_guard:
            return locks.setdefault(symbol, threading.Lock())

    def is_fresh(symbol: str) -> bool:
        path = store_path(symbol, "1d", root=store_root)
        return path.is_file() and time.time() - path.stat().st_mtime < REFRESH_AFTER.total_seconds()

    def is_hourly_fresh(symbol: str) -> bool:
        path = store_path(symbol, "1h", root=store_root)
        return path.is_file() and time.time() - path.stat().st_mtime < REFRESH_HOURLY_AFTER.total_seconds()

    def download(symbol: str) -> str | None:
        """Sembolü indirip depoya yazar. Döner: hata mesajı ya da None."""
        end = (today() + timedelta(days=1)).isoformat()  # [start, end): bugün dahil
        result = update_store([symbol], HISTORY_START, end, source=source, root=store_root)
        return result["hatalar"].get(symbol)

    def read_or_download(symbol: str, timeframe: str) -> tuple[pd.DataFrame, str | None]:
        """Depodaki mumlar ve varsa uyarı. Depoda yoksa indirir; eskiyse yeniler."""
        with symbol_lock(symbol):
            warning = None
            if timeframe in HOURLY_TIMEFRAMES:
                if not is_hourly_fresh(symbol):
                    error = None
                    try:
                        result = intraday.update_hourly_store([symbol], source=hourly_source, root=store_root)
                        error = result.get("hatalar", {}).get(symbol)
                    except Exception as exc:
                        error = str(exc)
                    if error is not None:
                        if not store_path(symbol, "1h", root=store_root).is_file():
                            raise HTTPException(502, f"{symbol} için saatlik veri alınamadı: {error}")
                        warning = f"Veri güncellenemedi, son kaydedilen veri gösteriliyor ({error})"
                return intraday.read_hourly(symbol, timeframe, root=store_root), warning
            else:
                if not is_fresh(symbol):
                    error = download(symbol)
                    if error is not None:
                        if not store_path(symbol, "1d", root=store_root).is_file():
                            raise HTTPException(502, f"{symbol} için veri alınamadı: {error}")
                        warning = f"Veri güncellenemedi, son kaydedilen veri gösteriliyor ({error})"
                return read_prices(symbol, timeframe=timeframe, root=store_root), warning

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
        if timeframe not in VALID_TIMEFRAMES:
            raise HTTPException(400, f"Bilinmeyen zaman dilimi: {timeframe!r}. Geçerli: {', '.join(VALID_TIMEFRAMES)}")
        df, warning = read_or_download(symbol, timeframe)
        return {
            "symbol": symbol,
            "name": info["name"],
            "currency": info["currency"],
            "timeframe": timeframe,
            "candles": candles_to_json(df),
            "warning": warning,
        }

    @app.get("/api/indicators")
    def indicators() -> list[dict]:
        """Kayıtlı göstergeleri ve tanımlarını döndürür (G-078)."""
        return [
            {
                "name": defn.name,
                "title": defn.title,
                "display": defn.display,
                "levels": list(defn.levels),
                "outputs": defn.outputs,
                "params": defn.param_specs,
            }
            for name in registry.names()
            for defn in [registry.get(name)]
        ]

    @app.get("/api/indicator")
    def indicator(  # async değil: indirme ve hesap sunucunun diğer isteklerini bekletmesin
        request: Request,
        symbol: str = Query(...),
        timeframe: str = Query("1d"),
        name: str = Query(...)
    ) -> dict:
        """Belirli bir sembol ve parametreler için gösterge değerlerini hesaplar (G-078)."""
        try:
            get_symbol(symbol)
        except KeyError:
            raise HTTPException(404, f"Bilinmeyen sembol: {symbol}")

        if timeframe not in VALID_TIMEFRAMES:
            raise HTTPException(400, f"Bilinmeyen zaman dilimi: {timeframe!r}. Geçerli: {', '.join(VALID_TIMEFRAMES)}")

        try:
            defn = registry.get(name)
        except ValueError as e:
            raise HTTPException(400, str(e))

        # Parametrelerin query string'den ayıklanması ve tür dönüşümü
        params = {}
        query_dict = dict(request.query_params)
        fixed_params = {"symbol", "timeframe", "name"}

        for key, val in query_dict.items():
            if key in fixed_params:
                continue
            if key not in defn.param_specs:
                raise HTTPException(400, f"Bilinmeyen parametre: {key}")
            
            spec = defn.param_specs[key]
            try:
                if spec["type"] == "int":
                    params[key] = int(val)
                elif spec["type"] == "float":
                    params[key] = float(val)
                else:
                    params[key] = val
            except ValueError:
                raise HTTPException(400, f"{key} parametresi geçersiz bir sayı.")

        # Verinin yüklenmesi ve hesaplama
        df, warning = read_or_download(symbol, timeframe)
        df = clean_candles(df) if not df.empty else df  # grafiğin gördüğü mumlarla aynı (G-078)
        try:
            result_df = registry.compute(name, df, **params)
        except ValueError as e:
            raise HTTPException(400, str(e))

        # Kullanılan parametrelerin (varsayılanlar dahil) toplanması
        final_params = {}
        for p_name, spec in defn.param_specs.items():
            final_params[p_name] = params.get(p_name, spec.get("default"))

        # Zaman indeksinin UNIX saniyesine çevrilmesi
        idx = pd.DatetimeIndex(result_df.index)
        idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
        times = (idx - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(seconds=1)

        # Çıktıların formatlanması (NaN değerlerin elenmesi)
        series = []
        for out in defn.outputs:
            pts = []
            if out in result_df.columns:
                vals = result_df[out].to_numpy(float)
                for t, v in zip(times, vals):
                    if math.isfinite(v):
                        pts.append({"time": int(t), "value": float(v)})
            series.append({"output": out, "points": pts})

        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "name": name,
            "title": defn.title,
            "display": defn.display,
            "levels": list(defn.levels),
            "params": final_params,
            "series": series,
            "warning": warning
        }

    @app.get("/api/financials")
    def financials(  # async değil: indirme sunucunun diğer isteklerini bekletmesin
        symbol: str = Query(...),
        period: str = Query("annual"),
    ) -> dict:
        """Şirketin finansal tablolarını ve özet oranlarını döndürür (G-087)."""
        try:
            get_symbol(symbol)
        except KeyError:
            raise HTTPException(404, f"Bilinmeyen sembol: {symbol}") from None

        if period not in ("annual", "quarterly"):
            raise HTTPException(400, f"Geçersiz dönem: {period}. 'annual' veya 'quarterly' olmalıdır.")

        cache_dir = Path(store_root) / "finansallar" if store_root is not None else None
        try:
            return get_financials(
                symbol=symbol,
                period=period,
                source=financials_source,
                cache_dir=cache_dir,
            )
        except Exception as exc:
            raise HTTPException(502, f"{symbol} için finansal tablolar alınamadı: {exc}") from exc

    @app.get("/api/watchlists")
    def get_watchlists():
        """Hazır ve kullanıcı izleme listelerini döndürür (G-083)."""
        all_lists = watchlists.load_watchlists()
        return [
            {"name": name, "symbols": syms, "builtin": name in watchlists.BUILTIN}
            for name, syms in all_lists.items()
        ]

    @app.put("/api/watchlists/{name}")
    def put_watchlist(name: str, data: WatchlistUpdate):
        """Kullanıcı izleme listesini kaydeder veya günceller (G-083)."""
        try:
            watchlists.save_watchlist(name, data.symbols)
            return {"name": name, "symbols": data.symbols, "builtin": False}
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.delete("/api/watchlists/{name}")
    def delete_watchlist(name: str):
        """Kullanıcı izleme listesini siler (G-083)."""
        if name in watchlists.BUILTIN:
            raise HTTPException(400, f"{name} hazır bir liste; silinemez.")

        # ui/watchlists.delete_watchlist olmayan listeyi sessizce geçer, ancak API 404 dönmeli.
        all_lists = watchlists.load_watchlists()
        if name not in all_lists:
            raise HTTPException(404, f"Liste bulunamadı: {name}")

        watchlists.delete_watchlist(name)
        return {"status": "ok"}

    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html")

    return app
