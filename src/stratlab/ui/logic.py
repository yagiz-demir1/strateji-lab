'''Streamlit arayuzu icin arka plan hesaplama mantigi (G-019, G-025, G-030, G-036, G-038).'''

import pandas as pd
from stratlab.data.loader import load_prices
from stratlab.data.cleaning import clean_prices
from stratlab.strategies import STRATEGIES
from stratlab.ui.params import build_strategy
from stratlab.engine.backtest import run_backtest
from stratlab.metrics import (
    total_return,
    annual_return,
    annual_volatility,
    sharpe,
    max_drawdown,
)
from stratlab.metrics.trades import trade_count, hit_rate
from stratlab.reports.comparison import comparison_table
from stratlab.validation.holdout import split_holdout


def run_selected(
    ticker: str,
    strategy: str,
    start: str,
    end: str,
    cost_bps: float,
    source=None,
    cache_dir: str = ".cache/prices",
    period: str | None = None,
    params: dict | None = None,
) -> dict:
    '''Secilen varlik ve strateji icin backtest calistirir.

    Sermaye egrilerini, metrikleri, karsilastirma tablosunu, temizlenmis fiyatlari ("prices") ve
    strateji pozisyonlarini ("positions") dondurur. period parametresi 'gelistirme' veya 'final' ise
    veriler split_holdout ile o doneme kesilir. params verilirse build_strategy ile kullanilir.
    '''
    df = load_prices(ticker, start, end, source=source, cache_dir=cache_dir)
    
    # G-023: Veri temizligi
    df, notes = clean_prices(df)
    
    if df.empty:
        raise ValueError("Temizlik sonrasi veri bos kaldi.")

    close = df["close"]
    
    if params is not None:
        strat_func = build_strategy(strategy, params)
    else:
        strat_func = STRATEGIES[strategy]
        
    positions = strat_func(close)

    # G-030: Eger period belirtilmisse veriyi ve pozisyonlari ayrilmis doneme kes
    if period is not None:
        dev_df, hold_df = split_holdout(df, years=2)
        if period == "gelistirme":
            target_df = dev_df
        elif period == "final":
            target_df = hold_df
        else:
            raise ValueError(f"Bilinmeyen period: {period}")
        
        if target_df.empty:
            raise ValueError(f"'{period}' donemi icin veri yok (veri 2 yildan uzun olmali).")

        close = target_df["close"]
        positions = positions.loc[target_df.index]
        df = df.loc[target_df.index]

    strat_bt = run_backtest(close, positions, cost_bps=cost_bps)
    benchmark_positions = pd.Series(1, index=close.index)
    bench_bt = run_backtest(close, benchmark_positions, cost_bps=cost_bps)

    t_count = trade_count(positions)
    h_rate = hit_rate(close, positions)

    metrics = {
        "Toplam Getiri": total_return(strat_bt["equity"]),
        "Al-tut Toplam Getiri": total_return(bench_bt["equity"]),
        "Yıllık Getiri": annual_return(strat_bt["equity"]),
        "Yıllık Volatilite": annual_volatility(strat_bt["equity"]),
        "Sharpe Oranı": sharpe(strat_bt["equity"]),
        "En Büyük Düşüş": max_drawdown(strat_bt["equity"]),
        "İşlem Sayısı": t_count,
        "İsabet Oranı": h_rate,
    }

    comp_df = comparison_table(strat_bt["equity"], bench_bt["equity"])

    return {
        "strat_equity": strat_bt["equity"],
        "bench_equity": bench_bt["equity"],
        "metrics": metrics,
        "comparison": comp_df,
        "notes": notes,
        "prices": df,
        "positions": positions,
    }
