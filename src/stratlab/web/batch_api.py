"""Toplu test API'si (G-108). `create_app` bu yolu bağlar.

`POST /api/strategy/batch` `{"code", "universe", "cost_bps"}`: Python stratejisini bir izleme listesinin bütün
sembollerinde çalıştırır; sembol başına sonucu al-tut'la yan yana döndürür.

- Sadece kendi sayfamızdan kabul edilir (kod çalıştırır).
- Sadece geliştirme dönemi: kod sabit final sınırından (G-045) sonraki veriyi görmez. Final testi tek sembolde,
  uyarıyla yapılır (`/api/strategy/test`); otuz sembolde birden final açmak o veriyi tek seferde tüketirdi.
- Her sembol bir deneme sayılır (kaynak "ekran"): deflated Sharpe eşiği denenen her şeyi görsün.
"""

import statistics
from collections import Counter
from typing import Callable

import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

import stratlab.ui.watchlists as watchlists
from stratlab.data.cash import cash_series
from stratlab.data.symbols import get_symbol
from stratlab.engine.backtest import run_backtest, run_buy_and_hold
from stratlab.engine.portfolio import align_closes
from stratlab.metrics import equity_metrics, finite_or_none, trade_count
from stratlab.research.evaluate import evaluate_candidate
from stratlab.results.db import count_trials, log_trial
from stratlab.strategies.sandbox import check_code, run_strategy_code_many
from stratlab.ui.saved_strategies import MAX_CODE
from stratlab.web.assumptions import Assumptions, measure_currency, measured, symbol_currency, usd_per_unit
from stratlab.web.history_api import remember
from stratlab.web.real_returns import inflation_between, real_return
from stratlab.web.research_api import final_boundary

MAX_SYMBOLS = 150
SUMMARY_KEYS = ("total_return", "sharpe", "max_drawdown")


class StrategyBatch(BaseModel):
    """Toplu test isteği (G-108)."""
    code: str = Field(min_length=1, max_length=MAX_CODE)
    universe: str
    cost_bps: float = Field(default=10.0, ge=0, le=500)
    params: dict | None = None
    assumptions: Assumptions = Assumptions()  # test varsayımları (G-111)


def _display_name(symbol: str) -> str:
    try:
        return str(get_symbol(symbol)["name"])
    except KeyError:
        return symbol


def symbol_row(symbol: str, close: pd.Series, positions: pd.Series, cost_bps: float, options: dict | None = None,
               risk_free: pd.Series | None = None, inflation: float | None = None) -> dict:
    """Bir sembolün satırı: strateji ve al-tut metrikleri (tek sembol testiyle aynı hesap).

    close ölçüm para birimindedir; options `run_backtest`'in varsayım seçenekleridir (G-111; nakit faizi dahil).
    risk_free verilirse Sharpe faize göre ölçülür; inflation (dönem enflasyonu) verilirse reel getiriler dolar (G-122).
    """
    options = options or {}
    positions = positions.loc[close.index]
    strategy = equity_metrics(run_backtest(close, positions, cost_bps=cost_bps, **options)["equity"], risk_free)
    benchmark = equity_metrics(run_buy_and_hold(close, cost_bps=cost_bps, **options)["equity"], risk_free)
    sharpe, bench_sharpe = finite_or_none(strategy["sharpe"]), finite_or_none(benchmark["sharpe"])
    total, bench_total = finite_or_none(strategy["total_return"]), finite_or_none(benchmark["total_return"])
    return {
        "symbol": symbol,
        "name": _display_name(symbol),
        "total_return": total,
        "real_total_return": real_return(total, inflation),
        "bench_real_total_return": real_return(bench_total, inflation),
        "sharpe": sharpe,
        "max_drawdown": finite_or_none(strategy["max_drawdown"]),
        "trades": int(trade_count(positions)),
        "bench_total_return": bench_total,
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

        # G-111: her sembol kendi ölçüm serisiyle (USD çevrimi, açılış fiyatı). Çevrilemeyen sembol hata listesine girer.
        errors = dict(result.get("errors") or {})
        notes: list[str] = []
        rows, measured_frames = [], {}
        inflations: dict[tuple, tuple] = {}  # (para birimi, ilk gün, son gün) → (bilgi, not): dosya bir kez okunur
        real_missing: list[tuple[str, str]] = []
        for symbol, series in list(positions.items()):
            try:
                close, options, risk_free, symbol_notes = measured(development[symbol], symbol, body.assumptions, read_daily)
            except ValueError as exc:
                errors[symbol] = str(exc)
                del positions[symbol]
                continue
            key = (measure_currency(symbol, body.assumptions), close.index[0], close.index[-1])
            if key not in inflations:
                inflations[key] = inflation_between(key[1], key[2], key[0])
            info, real_note = inflations[key]
            if info is None:
                real_missing.append((symbol, real_note))
            rows.append(symbol_row(symbol, close, series, body.cost_bps, options, risk_free,
                                   info["inflation"] if info else None))
            measured_frames[symbol] = development[symbol].assign(close=close)
            notes += [f"{symbol}: {text}" for text in symbol_notes if "açılış fiyatı yoktu" in text]
            notes += [text for text in symbol_notes if "faiz verisi" in text and text not in notes]  # para başına bir kez
        if not rows:
            raise HTTPException(400, "Hiçbir sembol test edilemedi: " + "; ".join(errors.values()))
        if real_missing and len(real_missing) == len(rows):
            notes.append(real_missing[0][1])
        elif real_missing:
            symbol, reason = real_missing[0]
            notes.append(f"Reel getiri {len(real_missing)} sembolde hesaplanmadı (ör. {symbol}: "
                         f"{reason.removeprefix('Reel getiri hesaplanmadı: ')})")
        rows.sort(key=lambda row: (row["sharpe"] is None, -(row["sharpe"] or 0.0), row["symbol"]))
        for row in rows:
            prices = development[row["symbol"]]
            log_trial(results_db, {
                "ticker": row["symbol"], "strategy": f"python:{result['name']}", "params": result["params"],
                "start": prices.index[0].date().isoformat(), "end": prices.index[-1].date().isoformat(),
                "period": "gelistirme", "source": "ekran",
            })

        # Portföy özeti kapanış fiyatlarıyla hesaplanır. Ertesi gün açılışı seçiliyse pozisyonlar bir gün
        # geciktirilir (işlem ertesi günün kapanışında): portföy motorunda açılış fiyatı yok, bu en yakın temkinli hesap.
        portfolio_positions = positions
        if body.assumptions.execution == "next_open":
            portfolio_positions = {symbol: series.shift(1).fillna(0) for symbol, series in positions.items()}
            notes.append("Portföy özeti: işlemler ertesi günün kapanışında varsayıldı (portföy hesabında açılış fiyatı yok).")
        if body.assumptions.currency == "USD":
            notes.append("Sonuçlar USD bazında; sinyaller yerel fiyattan hesaplandı.")
        if body.assumptions.borrow_bps:
            notes.append("Portföy özeti ödünç maliyetini içermez; sembol satırları içerir.")
        # G-122: portföyde boştaki para da faiz kazanır; Sharpe ölçüm parasının faizine göre. Para birimi: sembollerin
        # çoğunluğununki (evrenler genelde tek para birimlidir).
        aligned = align_closes(measured_frames).index
        majority = Counter(symbol_currency(symbol) for symbol in measured_frames).most_common(1)[0][0]
        sample = next(symbol for symbol in measured_frames if symbol_currency(symbol) == majority)
        portfolio_currency = measure_currency(sample, body.assumptions)
        cash_returns = risk_free = None
        if body.assumptions.cash == "rate":
            try:
                rate = usd_per_unit(sample, aligned, read_daily) if portfolio_currency != majority else None
                cash = cash_series(aligned, majority, portfolio_currency, usd_per_unit=rate)
                cash_returns, risk_free = cash["idle"], cash["risk_free"]
            except ValueError as exc:
                notes.append(f"Portföy özeti nakit faizi olmadan hesaplandı: {exc}")
            if len({symbol_currency(symbol) for symbol in measured_frames}) > 1:
                notes.append(f"Portföy özeti: semboller farklı para birimlerinde; nakit faizi {majority} üzerinden hesaplandı.")
        portfolio = evaluate_candidate(measured_frames, portfolio_positions, body.cost_bps,
                                       cash_returns=cash_returns, risk_free=risk_free)
        portfolio_info, portfolio_real_note = inflation_between(portfolio["first_date"], portfolio["last_date"],
                                                                portfolio_currency)
        if portfolio_info is None and not real_missing:
            notes.append(portfolio_real_note)
        sharpes = [row["sharpe"] for row in rows if row["sharpe"] is not None]
        bench_sharpes = [row["bench_sharpe"] for row in rows if row["bench_sharpe"] is not None]
        lookahead = result.get("lookahead") or {}
        looked = lookahead.values() if isinstance(lookahead, dict) else [lookahead]
        start = min(frame.index[0] for frame in development.values()).date().isoformat()
        end = max(frame.index[-1] for frame in development.values()).date().isoformat()
        portfolio_metrics = {key: finite_or_none(portfolio["metrics"][key]) for key in SUMMARY_KEYS}
        portfolio_benchmark = {key: finite_or_none(portfolio["benchmark"][key]) for key in SUMMARY_KEYS}
        portfolio_inflation = portfolio_info["inflation"] if portfolio_info else None
        portfolio_metrics["real_total_return"] = real_return(portfolio_metrics["total_return"], portfolio_inflation)
        portfolio_benchmark["real_total_return"] = real_return(portfolio_benchmark["total_return"], portfolio_inflation)
        history_id = remember(  # G-117: toplu testin portföy özeti geçmişe yazılır
            results_db, kind="toplu", strategy=result["name"], target=body.universe, period="gelistirme",
            cost_bps=body.cost_bps, assumptions=body.assumptions.model_dump(), params=result["params"],
            metrics={**portfolio_metrics, "trades": sum(row["trades"] for row in rows)}, benchmark=portfolio_benchmark,
            start=start, end=end, code=body.code)
        return {
            "name": result["name"],
            "params": result["params"],
            "direction": result["direction"],
            "universe": body.universe,
            "period": "gelistirme",
            "cutoff": boundary.date().isoformat(),
            "start": start,
            "end": end,
            "rows": rows,
            "summary": {
                "tested": len(rows),
                "beat": sum(row["beat"] for row in rows),
                "median_sharpe": statistics.median(sharpes) if sharpes else None,
                "median_bench_sharpe": statistics.median(bench_sharpes) if bench_sharpes else None,
                # Eşit ağırlıklı portföy: her gün pozisyonda olan sembollere eşit pay (araştırma ajanıyla aynı hesap).
                "portfolio": portfolio_metrics,
                "benchmark": portfolio_benchmark,
            },
            "real": portfolio_info,  # portföy döneminin enflasyonu ve serisi; hesaplanamadıysa None
            "errors": errors,
            "assumptions": body.assumptions.model_dump(),
            "notes": notes,
            "history_id": history_id,
            "failed": failed,
            "lookahead": any(len(days) > 0 for days in looked),
            "trials": count_trials(results_db, "gelistirme", source="ekran"),
        }
