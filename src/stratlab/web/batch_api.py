"""Toplu test API'si (G-108). `create_app` bu yolu bağlar.

`POST /api/strategy/batch` `{"code", "universe", "cost_bps"}`: Python stratejisini bir izleme listesinin bütün
sembollerinde çalıştırır; sembol başına sonucu al-tut'la yan yana döndürür.

- Sadece kendi sayfamızdan kabul edilir (kod çalıştırır).
- Sadece geliştirme dönemi: kod sabit final sınırından (G-045) sonraki veriyi görmez. Final testi tek sembolde,
  uyarıyla yapılır (`/api/strategy/test`); otuz sembolde birden final açmak o veriyi tek seferde tüketirdi.
- Her sembol bir deneme sayılır (kaynak "ekran"): deflated Sharpe eşiği denenen her şeyi görsün.
"""

import math
import statistics
from typing import Callable

import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

import stratlab.ui.watchlists as watchlists
from stratlab.data.symbols import get_symbol
from stratlab.engine.backtest import run_backtest, run_buy_and_hold
from stratlab.metrics import equity_metrics, trade_count
from stratlab.research.evaluate import evaluate_candidate
from stratlab.results.db import count_trials, log_trial
from stratlab.strategies.sandbox import check_code, run_strategy_code_many
from stratlab.ui.saved_strategies import MAX_CODE
from stratlab.web.research_api import final_boundary

MAX_SYMBOLS = 150
SUMMARY_KEYS = ("total_return", "sharpe", "max_drawdown")


class StrategyBatch(BaseModel):
    """Toplu test isteği (G-108)."""
    code: str = Field(min_length=1, max_length=MAX_CODE)
    universe: str
    cost_bps: float = Field(default=10.0, ge=0, le=500)
    params: dict | None = None


def _finite(value) -> float | None:
    """JSON'a yazılabilen sayı: NaN ve sonsuz → None."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _display_name(symbol: str) -> str:
    try:
        return str(get_symbol(symbol)["name"])
    except KeyError:
        return symbol


def symbol_row(symbol: str, prices: pd.DataFrame, positions: pd.Series, cost_bps: float) -> dict:
    """Bir sembolün satırı: strateji ve al-tut metrikleri (tek sembol testiyle aynı hesap)."""
    close = prices["close"]
    positions = positions.loc[close.index]
    strategy = equity_metrics(run_backtest(close, positions, cost_bps=cost_bps)["equity"])
    benchmark = equity_metrics(run_buy_and_hold(close, cost_bps=cost_bps)["equity"])
    sharpe, bench_sharpe = _finite(strategy["sharpe"]), _finite(benchmark["sharpe"])
    return {
        "symbol": symbol,
        "name": _display_name(symbol),
        "total_return": _finite(strategy["total_return"]),
        "sharpe": sharpe,
        "max_drawdown": _finite(strategy["max_drawdown"]),
        "trades": int(trade_count(positions)),
        "bench_total_return": _finite(benchmark["total_return"]),
        "bench_sharpe": bench_sharpe,
        "beat": sharpe is not None and bench_sharpe is not None and sharpe > bench_sharpe,
    }


def register_batch_routes(app: FastAPI, *, read_daily: Callable[[str], pd.DataFrame], results_db: str,
                          check_own_page: Callable[[Request], None], runner: Callable | None = None) -> None:
    """Toplu test yolunu ekler. read_daily(sembol): günlük mumlar; runner: kodu evrende çalıştıran fonksiyon."""
    run_code = runner or run_strategy_code_many

    @app.post("/api/strategy/batch")
    def strategy_batch(request: Request, body: StrategyBatch) -> dict:  # async değil: test sunucuyu bekletmesin
        check_own_page(request)  # önce: reddedilen istekte hiçbir şey çalışmaz
        try:
            check_code(body.code)  # izin verilmeyen kod veri indirilmeden reddedilir
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        lists = watchlists.load_watchlists()
        symbols = lists.get(body.universe)
        if not symbols:
            raise HTTPException(400, f"Bilinmeyen ya da boş liste: {body.universe}")
        if len(symbols) > MAX_SYMBOLS:
            raise HTTPException(400, f"Toplu test en fazla {MAX_SYMBOLS} sembolle yapılır ({body.universe}: {len(symbols)}).")

        frames, failed = {}, []
        for symbol in symbols:
            try:
                frame = read_daily(symbol)
            except Exception:  # indirilemeyen sembol atlanır; cevapta listelenir
                frame = pd.DataFrame()
            if frame.empty:
                failed.append(symbol)
            else:
                frames[symbol] = frame
        if not frames:
            raise HTTPException(502, f"{body.universe} listesindeki hiçbir sembolün verisi yüklenemedi.")

        boundary = final_boundary(frames)
        development = {}
        for symbol, frame in frames.items():
            part = frame[frame.index < boundary]
            if part.empty:
                failed.append(symbol)  # sembolün bütün verisi final döneminde
            else:
                development[symbol] = part
        if not development:
            raise HTTPException(400, f"{body.universe} listesinde geliştirme döneminde veri yok.")

        try:
            result = run_code(body.code, development, params=body.params)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        positions = result["positions"]
        if not positions:
            raise HTTPException(400, "Strateji hiçbir sembolde çalışmadı.")

        rows = [symbol_row(symbol, development[symbol], series, body.cost_bps) for symbol, series in positions.items()]
        rows.sort(key=lambda row: (row["sharpe"] is None, -(row["sharpe"] or 0.0), row["symbol"]))
        for row in rows:
            prices = development[row["symbol"]]
            log_trial(results_db, {
                "ticker": row["symbol"], "strategy": f"python:{result['name']}", "params": result["params"],
                "start": prices.index[0].date().isoformat(), "end": prices.index[-1].date().isoformat(),
                "period": "gelistirme", "source": "ekran",
            })

        portfolio = evaluate_candidate({symbol: development[symbol] for symbol in positions}, positions, body.cost_bps)
        sharpes = [row["sharpe"] for row in rows if row["sharpe"] is not None]
        bench_sharpes = [row["bench_sharpe"] for row in rows if row["bench_sharpe"] is not None]
        lookahead = result.get("lookahead") or {}
        looked = lookahead.values() if isinstance(lookahead, dict) else [lookahead]
        return {
            "name": result["name"],
            "params": result["params"],
            "direction": result["direction"],
            "universe": body.universe,
            "period": "gelistirme",
            "cutoff": boundary.date().isoformat(),
            "start": min(frame.index[0] for frame in development.values()).date().isoformat(),
            "end": max(frame.index[-1] for frame in development.values()).date().isoformat(),
            "rows": rows,
            "summary": {
                "tested": len(rows),
                "beat": sum(row["beat"] for row in rows),
                "median_sharpe": statistics.median(sharpes) if sharpes else None,
                "median_bench_sharpe": statistics.median(bench_sharpes) if bench_sharpes else None,
                # Eşit ağırlıklı portföy: her gün pozisyonda olan sembollere eşit pay (araştırma ajanıyla aynı hesap).
                "portfolio": {key: _finite(portfolio["metrics"][key]) for key in SUMMARY_KEYS},
                "benchmark": {key: _finite(portfolio["benchmark"][key]) for key in SUMMARY_KEYS},
            },
            "errors": dict(result.get("errors") or {}),
            "failed": failed,
            "lookahead": any(len(days) > 0 for days in looked),
            "trials": count_trials(results_db, "gelistirme", source="ekran"),
        }
