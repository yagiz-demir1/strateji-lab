"""Parametre taraması API'si (G-112). `create_app` bu yolu bağlar.

`POST /api/strategy/sweep` `{"code", "symbol", "grid", "cost_bps", "assumptions"}`: Python stratejisini seçili
sembolde, parametre ızgarasının her kombinasyonuyla dener.

- Sadece kendi sayfamızdan kabul edilir (kod çalıştırır).
- Sadece geliştirme dönemi: kod sabit final sınırından (G-045) sonraki veriyi görmez. Tarama, doğası gereği çok
  deneme demektir; final verisinde yapılırsa o veri bir daha "görülmemiş" sayılamaz.
- Her çalışan kombinasyon bir deneme sayılır (kaynak "ekran").
- Hesap (`stratlab.validation.code_sweep.sweep_report`): kombinasyon tablosu, en iyinin deflated Sharpe'ı ve
  kayan pencere (eğitimde seç, sonraki yılda ölç).
"""

import itertools
from typing import Callable

import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from stratlab.data.symbols import get_symbol
from stratlab.results.db import count_trials, log_trial
from stratlab.strategies.sandbox import check_code, run_strategy_code_grid
from stratlab.ui.saved_strategies import MAX_CODE
from stratlab.validation.code_sweep import sweep_report
from stratlab.web.assumptions import Assumptions, measured
from stratlab.web.history_api import remember
from stratlab.web.research_api import final_boundary

MAX_PARAMS = 4
MAX_VALUES = 20
MAX_COMBOS = 200


class StrategySweep(BaseModel):
    """Parametre taraması isteği (G-112)."""
    code: str = Field(min_length=1, max_length=MAX_CODE)
    symbol: str
    grid: dict[str, list[int | float]]
    cost_bps: float = Field(default=10.0, ge=0, le=500)
    assumptions: Assumptions = Assumptions()


def grid_combos(grid: dict[str, list]) -> list[dict]:
    """Izgaranın bütün kombinasyonları (parametreler yazıldığı sırada). Sınır aşılırsa ya da boşsa ValueError."""
    if not grid:
        raise ValueError("Izgara boş: en az bir parametre ve değerleri gerekli.")
    if len(grid) > MAX_PARAMS:
        raise ValueError(f"Bir taramada en fazla {MAX_PARAMS} parametre değiştirilebilir ({len(grid)} verildi).")
    for name, values in grid.items():
        if not values:
            raise ValueError(f"{name}: en az bir değer gerekli.")
        if len(values) > MAX_VALUES:
            raise ValueError(f"{name}: en fazla {MAX_VALUES} değer verilebilir ({len(values)} verildi).")
    total = 1
    for values in grid.values():
        total *= len(dict.fromkeys(values))
    if total > MAX_COMBOS:
        raise ValueError(f"Tarama en fazla {MAX_COMBOS} kombinasyonla yapılır ({total} çıktı); ızgarayı küçült.")
    names = list(grid)
    return [dict(zip(names, combo)) for combo in itertools.product(*(list(dict.fromkeys(grid[n])) for n in names))]


def register_sweep_routes(app: FastAPI, *, read_daily: Callable[[str], pd.DataFrame], results_db: str,
                          check_own_page: Callable[[Request], None], runner: Callable | None = None) -> None:
    """Tarama yolunu ekler. read_daily(sembol): günlük mumlar; runner: kodu ızgarada çalıştıran fonksiyon."""
    run_grid = runner or run_strategy_code_grid

    @app.post("/api/strategy/sweep")
    def strategy_sweep(request: Request, body: StrategySweep) -> dict:  # async değil: tarama sunucuyu bekletmesin
        check_own_page(request)  # önce: reddedilen istekte hiçbir şey çalışmaz
        try:
            get_symbol(body.symbol)
        except KeyError:
            raise HTTPException(404, f"Bilinmeyen sembol: {body.symbol}") from None
        try:
            check_code(body.code)  # izin verilmeyen kod veri indirilmeden reddedilir
            combos = grid_combos(body.grid)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        try:
            prices = read_daily(body.symbol)
        except Exception as exc:
            raise HTTPException(502, f"{body.symbol} için veri alınamadı: {exc}") from None
        if prices.empty:
            raise HTTPException(502, f"{body.symbol} için veri yok.")
        boundary = final_boundary({body.symbol: prices})
        development = prices[prices.index < boundary]  # kod final dönemini hiç görmez
        if development.empty:
            raise HTTPException(400, f"{body.symbol} için geliştirme döneminde veri yok.")

        try:
            result = run_grid(body.code, development, combos)
            close, options, notes = measured(development, body.symbol, body.assumptions, read_daily)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        report = sweep_report(result["results"], close, cost_bps=body.cost_bps, options=options)

        start, end = development.index[0].date().isoformat(), development.index[-1].date().isoformat()
        for combo in report["combos"]:
            if combo.get("error"):
                continue
            log_trial(results_db, {
                "ticker": body.symbol, "strategy": f"python:{result['name']}", "params": combo["params"],
                "start": start, "end": end, "period": "gelistirme", "source": "ekran",
            })
        if report["walk_forward"] is None:
            notes.append("Kayan pencere hesaplanamadı: en az 4 yıllık geliştirme verisi gerekir (3 yıl eğitim + 1 yıl test).")
        history_id = remember(  # G-117: taramanın en iyi kombinasyonu geçmişe yazılır
            results_db, kind="tarama", strategy=result["name"], target=body.symbol, period="gelistirme",
            cost_bps=body.cost_bps, assumptions=body.assumptions.model_dump(), params=report["best"]["params"],
            metrics=report["best"], benchmark=report["benchmark"], start=start, end=end, code=body.code)
        return {
            "name": result["name"],
            "direction": result["direction"],
            "defaults": result["params"],
            "symbol": body.symbol,
            "period": "gelistirme",
            "cutoff": boundary.date().isoformat(),
            "start": start,
            "end": end,
            "grid": body.grid,
            "assumptions": body.assumptions.model_dump(),
            "notes": notes,
            **report,
            "lookahead": len(result["lookahead"]) > 0,
            "trials": count_trials(results_db, "gelistirme", source="ekran"),
            "history_id": history_id,
        }
