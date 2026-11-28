"""Fazla getiri bazlı Deflated Sharpe ve istatistikler için testler (G-035)."""

import numpy as np
import pandas as pd
import pytest

from stratlab.batch import run_batch
from stratlab.ui.logic import run_selected
from stratlab.validation.dsr import probabilistic_sharpe, expected_max_sharpe


def test_excess_returns_statistics_when_strategy_equals_benchmark():
    """Strateji eğrisi al-tut ile aynıysa fazla getiri sıfırdır: ex_sr_daily 0, çarpıklık 0, basıklık 3 ve DSR < 0.95."""
    from stratlab.batch import excess_return_stats

    dates = pd.bdate_range("2023-01-02", periods=300)
    equity = pd.Series(100 * np.exp(np.cumsum(np.random.default_rng(1).normal(0, 0.01, 300))), index=dates)

    ex_sr, ex_skew, ex_kurt = excess_return_stats(equity, equity.copy())
    assert (ex_sr, ex_skew, ex_kurt) == (0.0, 0.0, 3.0)
    dsr = probabilistic_sharpe(ex_sr, expected_max_sharpe(10, 0.01), 300, ex_skew, ex_kurt)
    assert dsr < 0.95


def test_excess_return_stats_example():
    """Görevdeki örnek: strateji [0.02, 0.00, 0.01], al-tut [0.01, 0.01, 0.00] → fazla getiri Sharpe ≈ 0.2887."""
    from stratlab.batch import excess_return_stats

    dates = pd.bdate_range("2024-01-01", periods=4)
    strat = pd.Series([1.0, 1.02, 1.02, 1.0302], index=dates)
    bench = pd.Series([1.0, 1.01, 1.0201, 1.0201], index=dates)
    ex_sr, _, _ = excess_return_stats(strat, bench)
    assert ex_sr == pytest.approx(0.288675, abs=1e-5)


def test_excess_statistics_match_run_selected(tmp_path):
    """Sahte kaynakla run_batch sonrası ex_sr_daily, run_selected eğrilerinden elle hesaplanan değere eşit olmalı."""
    db_path = str(tmp_path / "excess2.sqlite")
    
    def _wave_source(ticker, start, end):
        dates = pd.bdate_range(start, periods=600)
        close = 100 + 10 * np.sin(np.arange(600) / 10.0) + np.arange(600) * 0.05
        return pd.DataFrame({
            "open": close, "high": close, "low": close, "close": close, "volume": 1000
        }, index=dates)

    rows = run_batch(
        tickers=["AAPL"],
        strategies=["macd"],
        start="2023-01-01",
        end="2028-12-31",
        cost_bps=10.0,
        db_path=db_path,
        source=_wave_source,
        cache_dir=str(tmp_path / "cache")
    )
    row = rows.iloc[0]

    res = run_selected(
        "AAPL", "macd", "2023-01-01", "2028-12-31", 10.0,
        source=_wave_source, cache_dir=str(tmp_path / "cache"), period="gelistirme"
    )
    strat_ret = res["strat_equity"].pct_change().dropna()
    bench_ret = res["bench_equity"].pct_change().dropna()
    ex = strat_ret - bench_ret
    expected_sr = float(ex.mean() / ex.std()) if ex.std() != 0 else 0.0

    assert row["ex_sr_daily"] == pytest.approx(expected_sr, abs=1e-12)


def test_dsr_hand_calculated_with_excess_stats():
    """Elle hazırlanmış 3 satırda DSR, ex_sr_daily değerleriyle G-031 fonksiyonlarından elle hesaplanan değere eşit olmalı."""
    from stratlab.ui.compare import comparison_frame, add_deflated_sharpe

    runs = pd.DataFrame([
        {
            "id": 1, "ticker": "T1", "grp": "bist", "strategy": "s1", "period": "gelistirme",
            "total_return": 0.2, "bench_total_return": 0.1, "sharpe": 1.2, "bench_sharpe": 0.8,
            "max_drawdown": -0.1, "trades": 35, "ex_sr_daily": 0.04,
            "ex_ret_skew": 0.1, "ex_ret_kurt": 3.2, "n_days": 500, "error": None,
            "sr_daily": 0.05, "ret_skew": 0.0, "ret_kurt": 3.0
        },
        {
            "id": 2, "ticker": "T2", "grp": "bist", "strategy": "s2", "period": "gelistirme",
            "total_return": 0.1, "bench_total_return": 0.1, "sharpe": 0.8, "bench_sharpe": 0.8,
            "max_drawdown": -0.15, "trades": 32, "ex_sr_daily": 0.01,
            "ex_ret_skew": 0.0, "ex_ret_kurt": 3.0, "n_days": 500, "error": None,
            "sr_daily": 0.03, "ret_skew": 0.0, "ret_kurt": 3.0
        },
        {
            "id": 3, "ticker": "T3", "grp": "bist", "strategy": "s3", "period": "gelistirme",
            "total_return": -0.05, "bench_total_return": 0.1, "sharpe": 0.4, "bench_sharpe": 0.8,
            "max_drawdown": -0.2, "trades": 40, "ex_sr_daily": -0.02,
            "ex_ret_skew": -0.1, "ex_ret_kurt": 3.1, "n_days": 500, "error": None,
            "sr_daily": 0.01, "ret_skew": 0.0, "ret_kurt": 3.0
        }
    ])

    frame = comparison_frame(runs)
    enriched = add_deflated_sharpe(frame, runs)
    assert "DSR" in enriched.columns
    assert not enriched.empty

    # DSR fazla getiri istatistikleriyle: N = 3, varyans ex_sr_daily [0.04, 0.01, -0.02] üzerinden.
    var_ex = float(np.var([0.04, 0.01, -0.02], ddof=1))
    sr_star = expected_max_sharpe(3, var_ex)
    t1 = enriched[enriched["Varlık"] == "T1"].iloc[0]
    assert t1["DSR"] == pytest.approx(probabilistic_sharpe(0.04, sr_star, 500, 0.1, 3.2), abs=1e-9)
    # Mutlak DSR eski hesapla (sr_daily) ayrı sütunda kalır.
    var_abs = float(np.var([0.05, 0.03, 0.01], ddof=1))
    t1_abs = probabilistic_sharpe(0.05, expected_max_sharpe(3, var_abs), 500, 0.0, 3.0)
    assert t1["DSR (mutlak)"] == pytest.approx(t1_abs, abs=1e-9)
    assert bool(t1["Anlamlı"]) == bool(t1["DSR"] >= 0.95)
