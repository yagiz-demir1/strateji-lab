"""Python stratejileri için parametre taraması ve değerlendirme raporu modülü (G-112, G-120)."""

import json
import math
from typing import Any

import numpy as np
import pandas as pd

from stratlab.engine.backtest import run_backtest, run_buy_and_hold
from stratlab.metrics import equity_metrics, finite_or_none, trade_count
from stratlab.metrics.basic import sharpe
from stratlab.validation.dsr import deflated_sharpe
from stratlab.validation.walkforward import walk_forward_splits


def sweep_report(
    results: list[dict[str, Any]],
    close: pd.Series,
    cost_bps: float = 0.0,
    options: dict[str, Any] | None = None,
    train_years: int = 3,
    test_years: int = 1,
    risk_free: pd.Series | None = None,
) -> dict[str, Any]:
    """Izgarada koşturulan strateji sonuçlarından özet tarama raporu üretir.

    results: [{'params': dict, 'positions': pd.Series | None, 'error': str | None}, ...]
    close: Kapanış serisi (DatetimeIndex)
    cost_bps: Baz puan cinsinden komisyon ve kayma maliyeti
    options: run_backtest ve run_buy_and_hold için ek seçenekler (execution, open_prices vb.)
    train_years: Kayan pencere eğitim süresi (yıl)
    test_years: Kayan pencere test süresi (yıl)
    risk_free: Günlük risksiz getiri serisi (fazla getiri Sharpe hesabı için)
    """
    if risk_free is not None:
        if not risk_free.index.equals(close.index):
            raise ValueError("risk_free tarihleri close.index ile aynı değil")
        if risk_free.isna().any():
            raise ValueError("risk_free NaN içeriyor")

    opts = options or {}

    working_combos: list[dict[str, Any]] = []
    failed_combos: list[dict[str, Any]] = []

    for res in results:
        params = res.get("params", {})
        error_msg = res.get("error")
        positions = res.get("positions")

        if error_msg is not None or positions is None:
            failed_combos.append({"params": params, "error": str(error_msg or "Bilinmeyen hata")})
            continue

        backtest_res = run_backtest(close, positions, cost_bps=cost_bps, **opts)
        equity = backtest_res["equity"]
        eq_metrics = equity_metrics(equity, cash_returns=risk_free)

        sharpe_val = eq_metrics.get("sharpe")
        if sharpe_val is None or not math.isfinite(sharpe_val):
            sharpe_clean = 0.0
        else:
            sharpe_clean = float(sharpe_val)

        tot_ret = finite_or_none(eq_metrics.get("total_return"))
        tot_ret_clean = float(tot_ret) if tot_ret is not None else 0.0

        mdd = finite_or_none(eq_metrics.get("max_drawdown"))
        mdd_clean = float(mdd) if mdd is not None else 0.0

        n_trades = int(trade_count(positions))

        working_combos.append({
            "params": params,
            "total_return": tot_ret_clean,
            "sharpe": sharpe_clean,
            "max_drawdown": mdd_clean,
            "trades": n_trades,
            "_equity": equity,
        })

    if not working_combos:
        raise ValueError("çalışan kombinasyon yok")

    # Sharpe'a göre azalan sırada sırala; eşitlikte results sırası korunur
    sorted_working = sorted(working_combos, key=lambda c: c["sharpe"], reverse=True)

    combos = [
        {
            "params": c["params"],
            "total_return": c["total_return"],
            "sharpe": c["sharpe"],
            "max_drawdown": c["max_drawdown"],
            "trades": c["trades"],
        }
        for c in sorted_working
    ] + failed_combos

    best = combos[0]

    # Al-tut göstergesi (benchmark)
    bench_backtest = run_buy_and_hold(close, cost_bps=cost_bps, **opts)
    bench_equity = bench_backtest["equity"]
    bench_metrics = equity_metrics(bench_equity, cash_returns=risk_free)

    bench_tot = finite_or_none(bench_metrics.get("total_return"))
    bench_sh = finite_or_none(bench_metrics.get("sharpe"))
    bench_md = finite_or_none(bench_metrics.get("max_drawdown"))

    benchmark = {
        "total_return": float(bench_tot) if bench_tot is not None else 0.0,
        "sharpe": float(bench_sh) if bench_sh is not None else 0.0,
        "max_drawdown": float(bench_md) if bench_md is not None else 0.0,
    }

    # Deflated Sharpe
    if len(sorted_working) < 2:
        dsr_val = None
    else:
        daily_sharpes: list[float] = []
        for cand in sorted_working:
            cand_returns = cand["_equity"].pct_change().dropna()
            std = cand_returns.std()
            if std > 0 and not np.isnan(std):
                if risk_free is not None:
                    # Fazla getiri üzerinden günlük Sharpe (basic.sharpe paydası nominal std kullanır)
                    daily_sr = float((cand_returns - risk_free.loc[cand_returns.index]).mean() / std)
                else:
                    daily_sr = float(cand_returns.mean() / std)
            else:
                daily_sr = 0.0
            daily_sharpes.append(daily_sr)

        var_sr = float(np.var(daily_sharpes, ddof=1))
        best_equity = sorted_working[0]["_equity"]
        best_returns = best_equity.pct_change().dropna()
        if risk_free is not None:
            best_excess = best_returns - risk_free.loc[best_returns.index]
            calculated_dsr = deflated_sharpe(best_excess, n_trials=len(sorted_working), var_sr=var_sr)
        else:
            calculated_dsr = deflated_sharpe(best_returns, n_trials=len(sorted_working), var_sr=var_sr)
        dsr_val = float(calculated_dsr)

    # Kayan pencere (walk-forward)
    splits = walk_forward_splits(close.index, train_years=train_years, test_years=test_years)
    if not splits:
        walk_forward = None
    else:
        windows = []
        for train_idx, test_idx in splits:
            best_candidate = None
            best_sr = -float("inf")
            for cand in sorted_working:
                train_eq = cand["_equity"].loc[train_idx]
                rf_train = risk_free.loc[train_idx] if risk_free is not None else None
                cand_sr = sharpe(train_eq, cash_returns=rf_train)
                if cand_sr is None or not math.isfinite(cand_sr):
                    cand_sr = 0.0
                if best_candidate is None or cand_sr > best_sr:
                    best_sr = cand_sr
                    best_candidate = cand

            cand_eq = best_candidate["_equity"]
            test_ret = float(cand_eq.loc[test_idx[-1]] / cand_eq.loc[train_idx[-1]] - 1.0)
            bench_ret = float(bench_equity.loc[test_idx[-1]] / bench_equity.loc[train_idx[-1]] - 1.0)
            beat = bool(test_ret > bench_ret)

            windows.append({
                "train_start": train_idx[0].date().isoformat(),
                "train_end": train_idx[-1].date().isoformat(),
                "test_start": test_idx[0].date().isoformat(),
                "test_end": test_idx[-1].date().isoformat(),
                "params": best_candidate["params"],
                "test_return": test_ret,
                "bench_return": bench_ret,
                "beat": beat,
            })

        count = len(windows)
        beat_count = sum(1 for w in windows if w["beat"])
        oos_total_return = float(np.prod([1.0 + w["test_return"] for w in windows]) - 1.0)
        oos_bench_return = float(np.prod([1.0 + w["bench_return"] for w in windows]) - 1.0)
        distinct_params = len({json.dumps(w["params"], sort_keys=True) for w in windows})

        walk_forward = {
            "windows": windows,
            "count": count,
            "beat": beat_count,
            "oos_total_return": oos_total_return,
            "oos_bench_return": oos_bench_return,
            "distinct_params": distinct_params,
        }

    return {
        "combos": combos,
        "best": best,
        "benchmark": benchmark,
        "deflated_sharpe": dsr_val,
        "walk_forward": walk_forward,
    }
