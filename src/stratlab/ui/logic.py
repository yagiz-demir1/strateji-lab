"""Streamlit arayüzü için arka plan hesaplama mantığı (G-019, G-025, G-030, G-036, G-038, G-042, G-045, G-049)."""

import pandas as pd
from stratlab.data.loader import load_prices
from stratlab.data.cleaning import clean_prices
from stratlab.strategies import STRATEGIES
from stratlab.ui.params import build_strategy
from stratlab.strategies.rules import rule_positions
from stratlab.strategies.registry import get as get_strategy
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
    rules: tuple | None = None,
    cutoff: str | None = None,
    strategy_spec: dict | None = None,
) -> dict:
    """Seçilen varlık ve strateji için backtest çalıştırır.

    Sermaye eğrilerini, metrikleri, karşılaştırma tablosunu, temizlenmiş fiyatları ("prices") ve
    strateji pozisyonlarını ("positions") döndürür. period parametresi 'gelistirme' veya 'final' ise
    veriler split_holdout ile o döneme kesilir. params verilirse strateji build_strategy (G-038) ile
    bu parametrelerle kurulur; verilmezse STRATEGIES'teki varsayılan sürüm kullanılır. rules = (giriş, çıkış)
    verilirse strateji yerine kural kurucu (G-042) kullanılır; dönem kesmesi aynı biçimde uygulanır.
    cutoff verilirse dönem sınırı bu tarihtir (G-045); verilmezse kayan 2 yıl (G-030).
    strategy_spec = {"name": ..., "params": {...}} verilirse pozisyonlar kayıt sistemindeki stratejiyle
    (G-047; kombinasyon ve kural dahil) bütün fiyat tablosundan hesaplanır (G-049).
    "full_close": dönem kesmesinden önceki temizlenmiş kapanış serisi (veri özeti için).
    """
    df = load_prices(ticker, start, end, source=source, cache_dir=cache_dir)
    
    # G-023: Veri temizliği
    df, notes = clean_prices(df)
    
    if df.empty:
        raise ValueError("Temizlik sonrası veri boş kaldı.")

    close = df["close"]
    full_close = close
    if strategy_spec is not None:
        positions = get_strategy(strategy_spec["name"]).func(df, **strategy_spec.get("params", {}))
    elif rules is not None:
        positions = rule_positions(df, rules[0], rules[1])
    else:
        strat_func = build_strategy(strategy, params) if params is not None else STRATEGIES[strategy]
        positions = strat_func(close)

    # G-030: Eğer period belirtilmişse veriyi ve pozisyonları ayrılmış döneme kes
    if period is not None:
        dev_df, hold_df = split_holdout(df, years=2, cutoff=cutoff)
        if period == "gelistirme":
            target_df = dev_df
        elif period == "final":
            target_df = hold_df
        else:
            raise ValueError(f"Bilinmeyen period: {period}")
        
        if target_df.empty:
            # Ayrılmış dönem korunur: geliştirme dönemi boşsa bütün veriye geri dönülmez.
            raise ValueError(f"'{period}' dönemi için veri yok (veri 2 yıldan uzun olmalı).")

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
        "full_close": full_close,
    }
