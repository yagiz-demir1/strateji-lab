"""Aday stratejinin bir varlık evrenindeki değerlendirmesi (G-097, G-121).

Strateji her varlıkta pozisyon üretir. Portföyde ağırlık = pozisyon / o gün fiyatı olan varlık sayısı. Al-tut,
aynı varlıklarda eşit ağırlıklı portföydür; böylece her gün tam pozisyonda olan strateji al-tut'la aynıdır.
Motor `run_portfolio` (ağırlık t kapanışında belirlenir, t+1 getirisine uygulanır).
G-121: `cash_returns` verilirse boşta kalan pay faiz kazanır; Sharpe `risk_free`'ye (yoksa `cash_returns`'e) göre ölçülür.
"""

import numpy as np
import pandas as pd

from vela.engine.portfolio import align_closes, equal_weight, run_portfolio
from vela.metrics import equity_metrics, finite_or_none, trade_count
from vela.validation.walkforward import walk_forward_splits

TRAIN_YEARS = 3
TEST_YEARS = 1
COST_MULTIPLIER = 2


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


def evaluate_candidate(
    frames: dict[str, pd.DataFrame], positions: dict[str, pd.Series], cost_bps: "float | dict[str, float]",
    cash_returns: pd.Series | None = None, risk_free: pd.Series | None = None
) -> dict:
    """Adayın evrendeki sonucu (JSON'a hazır).

    Döner: `metrics` (beş sermaye metriği ve `trades`), `benchmark`, `stats` (al-tut'a göre fazla günlük
    getirinin Sharpe'ı, çarpıklığı, basıklığı, gün sayısı), `windows` (3/1 yıl kayan pencerenin test yılları),
    `cost` (iki kat maliyette fark), `curves` (haftalık sermaye eğrileri).
    """
    closes = align_closes({symbol: frames[symbol] for symbol in frames})
    weights = portfolio_weights(closes, positions)
    
    sr_base = risk_free if risk_free is not None else cash_returns
    strategy = run_portfolio(closes, weights, cost_bps=cost_bps, cash_returns=cash_returns)
    benchmark = run_portfolio(closes, equal_weight(closes), cost_bps=cost_bps, cash_returns=cash_returns)

    metrics = {key: finite_or_none(value) for key, value in equity_metrics(strategy["equity"], cash_returns=sr_base).items()}
    metrics["trades"] = int(sum(trade_count(series) for series in positions.values()))
    bench = {key: finite_or_none(value) for key, value in equity_metrics(benchmark["equity"], cash_returns=sr_base).items()}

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

    # Piyasaya göre maliyette (sembol başına sözlük) iki kat her sembolde; raporda ortalama yazılır.
    if isinstance(cost_bps, dict):
        double = {symbol: COST_MULTIPLIER * value for symbol, value in cost_bps.items()}
        # hacme göre maliyette (G-310) değer günlük seri: sembolün dönem ortalaması
        shown = float(np.mean([value.mean() if isinstance(value, pd.Series) else value for value in cost_bps.values()]))
        shown_double = COST_MULTIPLIER * shown
    else:
        double, shown, shown_double = COST_MULTIPLIER * cost_bps, cost_bps, COST_MULTIPLIER * cost_bps
    strategy_double = equity_metrics(run_portfolio(closes, weights, cost_bps=double, cash_returns=cash_returns)["equity"], cash_returns=sr_base)["total_return"]
    benchmark_double = equity_metrics(run_portfolio(closes, equal_weight(closes), cost_bps=double, cash_returns=cash_returns)["equity"], cash_returns=sr_base)[
        "total_return"]
    cost = {"cost_bps": shown, "double_cost_bps": shown_double,
            "excess": finite_or_none(metrics["total_return"] - bench["total_return"]),
            "excess_at_double": finite_or_none(strategy_double - benchmark_double)}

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
