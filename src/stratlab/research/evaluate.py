"""Aday stratejinin bir varlık evrenindeki değerlendirmesi (G-097).

Strateji her varlıkta pozisyon üretir. Portföyde ağırlık = pozisyon / o gün fiyatı olan varlık sayısı. Al-tut,
aynı varlıklarda eşit ağırlıklı portföydür; böylece her gün tam pozisyonda olan strateji al-tut'la aynıdır.
Motor `run_portfolio` (ağırlık t kapanışında belirlenir, t+1 getirisine uygulanır).
"""

import math

import numpy as np
import pandas as pd

from stratlab.engine.portfolio import align_closes, equal_weight, run_portfolio
from stratlab.metrics import equity_metrics, trade_count
from stratlab.validation.walkforward import walk_forward_splits

TRAIN_YEARS = 3
TEST_YEARS = 1
COST_MULTIPLIER = 2


def _finite(value) -> float | None:
    value = float(value)
    return value if math.isfinite(value) else None


def portfolio_weights(closes: pd.DataFrame, positions: dict[str, pd.Series]) -> pd.DataFrame:
    """Pozisyonlar → portföy ağırlıkları (pozisyon / o gün fiyatı olan varlık sayısı)."""
    available = closes.notna()
    frame = pd.DataFrame({symbol: series for symbol, series in positions.items()})
    frame = frame.reindex(index=closes.index, columns=closes.columns).ffill().fillna(0.0).where(available, 0.0)
    count = available.sum(axis=1).replace(0, np.nan)
    return frame.div(count, axis=0).fillna(0.0)


def weekly_points(equity: pd.Series) -> list[dict]:
    """Haftanın son değeri → [{time (UNIX saniyesi), value}] (grafik için)."""
    weekly = equity.resample("W").last().dropna()
    times = pd.DatetimeIndex(weekly.index)
    times = times.tz_localize("UTC") if times.tz is None else times.tz_convert("UTC")
    return [{"time": int(t.timestamp()), "value": float(v)} for t, v in zip(times, weekly.to_numpy())]


def _period_return(equity: pd.Series, dates: pd.DatetimeIndex) -> float:
    """Test penceresinin getirisi: pencereden önceki son değerden pencerenin son değerine."""
    position = equity.index.get_indexer([dates[0]])[0]
    start = equity.iloc[position - 1] if position > 0 else equity.iloc[0]
    return float(equity.loc[dates[-1]] / start - 1)


def evaluate_candidate(frames: dict[str, pd.DataFrame], positions: dict[str, pd.Series], cost_bps: float) -> dict:
    """Adayın evrendeki sonucu (JSON'a hazır).

    Döner: `metrics` (beş sermaye metriği ve `trades`), `benchmark`, `stats` (al-tut'a göre fazla günlük
    getirinin Sharpe'ı, çarpıklığı, basıklığı, gün sayısı), `windows` (3/1 yıl kayan pencerenin test yılları),
    `cost` (iki kat maliyette fark), `curves` (haftalık sermaye eğrileri).
    """
    closes = align_closes({symbol: frames[symbol] for symbol in frames})
    weights = portfolio_weights(closes, positions)
    strategy = run_portfolio(closes, weights, cost_bps=cost_bps)
    benchmark = run_portfolio(closes, equal_weight(closes), cost_bps=cost_bps)

    metrics = {key: _finite(value) for key, value in equity_metrics(strategy["equity"]).items()}
    metrics["trades"] = int(sum(trade_count(series) for series in positions.values()))
    bench = {key: _finite(value) for key, value in equity_metrics(benchmark["equity"]).items()}

    excess = (strategy["returns"] - benchmark["returns"]).iloc[1:]
    std = float(excess.std())
    stats = {
        "ex_sr_daily": float(excess.mean() / std) if std > 1e-12 else 0.0,
        "ex_skew": float(excess.skew()) if std > 1e-12 else 0.0,
        "ex_kurt": float(excess.kurt() + 3.0) if std > 1e-12 else 3.0,
        "n_days": int(len(excess)),
    }

    windows = []
    for _, test in walk_forward_splits(closes.index, train_years=TRAIN_YEARS, test_years=TEST_YEARS):
        if len(test) == 0:
            continue
        strategy_return = _period_return(strategy["equity"], test)
        benchmark_return = _period_return(benchmark["equity"], test)
        windows.append({"start": test[0].date().isoformat(), "end": test[-1].date().isoformat(),
                        "strategy": strategy_return, "benchmark": benchmark_return,
                        "beat": strategy_return > benchmark_return})

    double = COST_MULTIPLIER * cost_bps
    strategy_double = equity_metrics(run_portfolio(closes, weights, cost_bps=double)["equity"])["total_return"]
    benchmark_double = equity_metrics(run_portfolio(closes, equal_weight(closes), cost_bps=double)["equity"])[
        "total_return"]
    cost = {"cost_bps": cost_bps, "double_cost_bps": double,
            "excess": _finite(metrics["total_return"] - bench["total_return"]),
            "excess_at_double": _finite(strategy_double - benchmark_double)}

    return {
        "metrics": metrics,
        "benchmark": bench,
        "stats": stats,
        "windows": windows,
        "cost": cost,
        "curves": {"equity": weekly_points(strategy["equity"]), "benchmark_equity": weekly_points(benchmark["equity"])},
        "first_date": closes.index[0].date().isoformat(),
        "last_date": closes.index[-1].date().isoformat(),
    }
