"""Web uygulamasının arka ucu (G-074, G-078, G-082, G-087, G-083, G-094).

Yeni arayüz (tarayıcıda çalışan sayfa, `static/`) veriyi buradan JSON olarak alır:
- `GET /api/symbols`: sembol listesi (`veri/semboller.csv`).
- `GET /api/candles?symbol=…&timeframe=…`: depodaki mumlar.
- `GET /api/indicators`: kayıtlı teknik göstergelerin listesi ve tanımları.
- `GET /api/indicator`: hesaplanmış gösterge değerleri.
- `GET /api/financials`: şirketin finansal tabloları ve temel oranları.
- `GET /api/watchlists`: hazır ve kullanıcı izleme listeleri.
- `POST /api/strategy/test`: Python stratejisini test eder (G-094).
- `GET /`: ön yüz.
"""

import math
import os
import threading
import urllib.parse
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from stratlab.data.fundamentals import get_financials
import stratlab.data.intraday as intraday
from stratlab.data.store import read_prices, store_path, update_store
from stratlab.data.symbols import get_symbol, load_symbols
from stratlab.engine.backtest import run_backtest, run_buy_and_hold
import stratlab.indicators.builtin  # noqa: F401
from stratlab.indicators import registry
from stratlab.metrics import equity_metrics, hit_rate, trade_count
from stratlab.results.db import count_trials, log_trial
from stratlab.strategies.sandbox import run_strategy_code
import stratlab.ui.watchlists as watchlists
from stratlab.ui.workshop import trade_list

STATIC_DIR = Path(__file__).resolve().parent / "static"


class StrategyTestRequest(BaseModel):
    code: str
    symbol: str
    timeframe: str = "1d"
    params: dict[str, Any] = {}
    cost_bps: float = 10.0


class WatchlistSymbols(BaseModel):
    symbols: list[str]


def _unix_seconds(ts: pd.Timestamp) -> int:
    if ts.tzinfo is None:
        ts = ts.tz_localize(UTC)
    else:
        ts = ts.tz_convert(UTC)
    return int(ts.timestamp())


def _clean_nan(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, (float, np.floating)):
        return None if (math.isnan(val) or math.isinf(val)) else float(val)
    if isinstance(val, (int, np.integer)):
        return int(val)
    return val


def _fmt_date(d: Any) -> str | None:
    if d is None:
        return None
    if isinstance(d, (pd.Timestamp, datetime, date)):
        return d.strftime("%Y-%m-%d")
    return str(d)[:10]


def _check_origin_and_host(request: Request) -> None:
    host_header = request.headers.get("host", "")
    host_name = host_header.split(":")[0] if host_header else ""
    host_port = host_header.split(":")[1] if ":" in host_header else ""

    if host_name not in ("127.0.0.1", "localhost"):
        raise HTTPException(status_code=403, detail="İzin verilmeyen Host.")

    origin = request.headers.get("origin")
    if origin is not None:
        if origin == "null":
            raise HTTPException(status_code=403, detail="İzin verilmeyen Origin.")
        parsed = urllib.parse.urlsplit(origin)
        if parsed.scheme not in ("http", "https"):
            raise HTTPException(status_code=403, detail="İzin verilmeyen Origin.")
        if parsed.hostname not in ("127.0.0.1", "localhost"):
            raise HTTPException(status_code=403, detail="İzin verilmeyen Origin.")

        origin_port = str(parsed.port) if parsed.port is not None else ("80" if parsed.scheme == "http" else "443")
        expected_port = host_port if host_port else ("80" if parsed.scheme == "http" else "443")
        if origin_port != expected_port:
            raise HTTPException(status_code=403, detail="İzin verilmeyen Origin portu.")


def create_app(
    source=None,
    store_root=None,
    hourly_source=None,
    symbols_path=None,
    financials_source=None,
    financials_cache_dir=None,
    results_db=None,
    **kwargs,
) -> FastAPI:
    app = FastAPI(title="Strateji Laboratuvarı API")

    target_results_db = results_db or os.environ.get("STRATLAB_SONUC_DB", "results/sonuclar.sqlite")

    candle_locks: dict[tuple[str, str], threading.Lock] = {}
    candle_locks_guard = threading.Lock()

    def get_candle_lock(symbol: str, tf: str) -> threading.Lock:
        with candle_locks_guard:
            key = (symbol, tf)
            if key not in candle_locks:
                candle_locks[key] = threading.Lock()
            return candle_locks[key]

    def read_or_download(symbol: str, timeframe: str) -> tuple[pd.DataFrame, str | None]:
        if timeframe not in ("1d", "1h", "2h", "4h"):
            raise HTTPException(status_code=400, detail=f"Desteklenmeyen zaman dilimi: {timeframe}")

        try:
            get_symbol(symbol, path=symbols_path)
        except (KeyError, FileNotFoundError):
            raise HTTPException(status_code=404, detail=f"Bilinmeyen sembol: {symbol}")

        lock = get_candle_lock(symbol, timeframe)
        with lock:
            path = store_path(symbol, timeframe=timeframe, root=store_root)
            warning = None
            needs_download = False

            if not path.is_file():
                needs_download = True
            else:
                try:
                    mtime = datetime.fromtimestamp(path.stat().st_mtime).date()
                    if mtime < date.today():
                        needs_download = True
                except OSError:
                    needs_download = True

            df = pd.DataFrame()
            if path.is_file():
                try:
                    df = read_prices(symbol, timeframe=timeframe, root=store_root)
                except Exception:
                    df = pd.DataFrame()

            if needs_download or df.empty:
                try:
                    if timeframe == "1d":
                        end_str = (date.today() + timedelta(days=1)).strftime("%Y-%m-%d")
                        res = update_store(
                            [symbol], start="2000-01-01", end=end_str, source=source, root=store_root
                        )
                        if symbol in res.get("hatalar", {}):
                            raise RuntimeError(res["hatalar"][symbol])
                    else:
                        res = intraday.update_hourly_store([symbol], source=hourly_source, root=store_root)
                        if symbol in res.get("hatalar", {}):
                            raise RuntimeError(res["hatalar"][symbol])
                    df = read_prices(symbol, timeframe=timeframe, root=store_root)
                except Exception as exc:
                    if df.empty:
                        raise HTTPException(status_code=502, detail=f"Veri indirilemedi: {exc}")
                    warning = f"Veri yenilenemedi, önbellekteki veri gösteriliyor ({exc})"

            return df, warning

    @app.get("/api/symbols")
    def get_symbols_endpoint():
        df = load_symbols(path=symbols_path)
        return df.to_dict(orient="records")

    @app.get("/api/candles")
    def get_candles(
        symbol: str = Query(...),
        timeframe: str = Query("1d"),
        from_ts: int | None = Query(None, alias="from"),
        to_ts: int | None = Query(None, alias="to"),
    ):
        df, warning = read_or_download(symbol, timeframe)

        if from_ts is not None:
            from_dt = pd.to_datetime(from_ts, unit="s", utc=True)
            if df.index.tz is None:
                from_dt = from_dt.tz_localize(None)
            df = df[df.index >= from_dt]

        if to_ts is not None:
            to_dt = pd.to_datetime(to_ts, unit="s", utc=True)
            if df.index.tz is None:
                to_dt = to_dt.tz_localize(None)
            df = df[df.index <= to_dt]

        candles = []
        for ts, row in df.iterrows():
            candles.append(
                {
                    "time": _unix_seconds(ts),
                    "open": float(row["open"]),
                    "high": float(row["high"]),
                    "low": float(row["low"]),
                    "close": float(row["close"]),
                    "volume": float(row["volume"]),
                }
            )

        return {"symbol": symbol, "timeframe": timeframe, "warning": warning, "candles": candles}

    @app.get("/api/indicators")
    def get_indicators_list():
        res = []
        for name in registry.names():
            d = registry.get(name)
            res.append(
                {
                    "name": d.name,
                    "title": d.title,
                    "display": d.display,
                    "outputs": list(d.outputs),
                    "levels": list(d.levels),
                    "params": d.param_specs,
                }
            )
        return res

    @app.get("/api/indicator")
    def get_indicator_data(request: Request):
        params = dict(request.query_params)
        symbol = params.pop("symbol", None)
        name = params.pop("name", None)
        timeframe = params.pop("timeframe", "1d")

        if not symbol or not name:
            raise HTTPException(status_code=400, detail="'symbol' ve 'name' parametreleri zorunludur.")

        try:
            defn = registry.get(name)
        except ValueError:
            raise HTTPException(status_code=404, detail=f"Bilinmeyen gösterge: {name}")

        df, warning = read_or_download(symbol, timeframe)
        if df.empty:
            raise HTTPException(status_code=404, detail="Fiyat verisi bulunamadı.")

        typed_params = {}
        for p_name, p_spec in defn.param_specs.items():
            if p_name in params:
                raw_val = params[p_name]
                p_type = p_spec.get("type", "int")
                try:
                    if p_type == "int":
                        typed_params[p_name] = int(raw_val)
                    elif p_type == "float":
                        typed_params[p_name] = float(raw_val)
                    else:
                        typed_params[p_name] = raw_val
                except ValueError:
                    raise HTTPException(status_code=400, detail=f"'{p_name}' parametresi geçersiz: {raw_val}")

        try:
            calc_df = registry.compute(name, df, **typed_params)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Gösterge hesaplanırken hata: {exc}")

        series = []
        for col in defn.outputs:
            if col in calc_df.columns:
                points = []
                for ts, val in calc_df[col].items():
                    cleaned = _clean_nan(val)
                    if cleaned is not None:
                        points.append({"time": _unix_seconds(ts), "value": cleaned})
                series.append({"name": col, "points": points})

        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "indicator": name,
            "params": typed_params,
            "display": defn.display,
            "levels": list(defn.levels),
            "series": series,
            "warning": warning,
        }

    @app.get("/api/financials")
    def get_company_financials(symbol: str = Query(...), period: str = Query("annual")):
        try:
            get_symbol(symbol, path=symbols_path)
        except (KeyError, FileNotFoundError):
            raise HTTPException(status_code=404, detail=f"Bilinmeyen sembol: {symbol}")

        try:
            data = get_financials(
                symbol,
                period=period,
                source=financials_source,
                cache_dir=financials_cache_dir,
            )
            return data
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Finansal veriler alınırken hata oluştu: {exc}")

    @app.get("/api/watchlists")
    def get_watchlists_endpoint():
        wl_dict = watchlists.load_watchlists()
        return [{"name": name, "symbols": syms} for name, syms in wl_dict.items()]

    @app.put("/api/watchlists/{name}")
    def save_watchlist_endpoint(name: str, payload: WatchlistSymbols):
        try:
            watchlists.save_watchlist(name, payload.symbols)
            return {"ok": True, "name": name, "symbols": payload.symbols}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.delete("/api/watchlists/{name}")
    def delete_watchlist_endpoint(name: str):
        try:
            watchlists.delete_watchlist(name)
            return {"ok": True, "name": name}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/strategy/test")
    def test_strategy(request: Request, payload: StrategyTestRequest):
        _check_origin_and_host(request)

        if payload.timeframe != "1d":
            raise HTTPException(status_code=400, detail="Şimdilik sadece günlük ('1d') zaman dilimi destekleniyor.")

        df, warning = read_or_download(payload.symbol, "1d")

        try:
            strat_res = run_strategy_code(payload.code, df, params=payload.params)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Strateji çalıştırma hatası: {exc}")

        strat_name = strat_res["name"]
        eff_params = strat_res["params"]
        direction = strat_res["direction"]
        positions = strat_res["positions"]
        lookahead = [_fmt_date(d) for d in strat_res["lookahead"]]

        backtest_res = run_backtest(df["close"], positions, cost_bps=payload.cost_bps)
        equity_series = backtest_res["equity"]
        eq_metrics = equity_metrics(equity_series)

        bench_res = run_buy_and_hold(df["close"], cost_bps=payload.cost_bps)
        bench_equity = bench_res["equity"]
        bench_metrics = equity_metrics(bench_equity)

        trades = trade_list(df["close"], positions)
        clean_trades = []
        for t in trades:
            clean_trades.append(
                {
                    "giris_tarihi": _fmt_date(t.get("giris_tarihi")),
                    "giris_fiyati": _clean_nan(t.get("giris_fiyati")),
                    "cikis_tarihi": _fmt_date(t.get("cikis_tarihi")),
                    "cikis_fiyati": _clean_nan(t.get("cikis_fiyati")),
                    "yon": t.get("yon"),
                    "getiri": _clean_nan(t.get("getiri")),
                    "gun": _clean_nan(t.get("gun")),
                }
            )

        equity_points = [{"time": _unix_seconds(ts), "value": float(val)} for ts, val in equity_series.items()]
        bench_points = [{"time": _unix_seconds(ts), "value": float(val)} for ts, val in bench_equity.items()]

        metrics_dict = {
            "total_return": eq_metrics["total_return"],
            "annual_return": eq_metrics["annual_return"],
            "annual_volatility": eq_metrics["annual_volatility"],
            "sharpe": eq_metrics["sharpe"],
            "max_drawdown": eq_metrics["max_drawdown"],
            "trades": int(trade_count(positions)),
            "hit_rate": _clean_nan(hit_rate(df["close"], positions)),
        }

        benchmark_dict = {
            "total_return": bench_metrics["total_return"],
            "sharpe": bench_metrics["sharpe"],
            "max_drawdown": bench_metrics["max_drawdown"],
        }

        db_file = str(target_results_db)
        log_trial(
            db_file,
            {
                "ticker": payload.symbol,
                "strategy": f"python:{strat_name}",
                "params": eff_params,
                "period": "gelistirme",
                "source": "ekran",
            },
        )

        current_trials = count_trials(db_file, "gelistirme", source="ekran")

        return {
            "name": strat_name,
            "params": eff_params,
            "direction": direction,
            "warning": warning,
            "metrics": metrics_dict,
            "benchmark": benchmark_dict,
            "equity": equity_points,
            "benchmark_equity": bench_points,
            "trades": clean_trades,
            "lookahead": lookahead,
            "trials": current_trials,
        }

    @app.get("/")
    def get_index():
        index_path = STATIC_DIR / "index.html"
        if not index_path.is_file():
            raise HTTPException(status_code=404, detail="index.html bulunamadı.")
        return FileResponse(index_path)

    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    return app
