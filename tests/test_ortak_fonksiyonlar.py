"""Tekrar eden hesapların ortak fonksiyonları (01.12 sadeleştirme): tek yerde tanımlı, eskisiyle aynı sonuç."""

import numpy as np
import pandas as pd
import pytest

from stratlab.engine.backtest import run_backtest, run_buy_and_hold
from stratlab.metrics import (
    METRIC_LABELS,
    annual_return,
    annual_volatility,
    equity_metrics,
    max_drawdown,
    sharpe,
    total_return,
)
from stratlab.reports.comparison import comparison_table


def _prices(n=300, seed=3):
    rng = np.random.default_rng(seed)
    index = pd.bdate_range("2022-01-03", periods=n)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, n))), index=index)


def test_equity_metrics_match_the_single_metric_functions():
    equity = _prices()
    cash = pd.Series(0.0001, index=equity.index)
    result = equity_metrics(equity, cash)
    assert list(result) == list(METRIC_LABELS)
    assert result["total_return"] == total_return(equity)
    assert result["annual_return"] == annual_return(equity)
    assert result["annual_volatility"] == annual_volatility(equity)
    assert result["sharpe"] == sharpe(equity, cash_returns=cash)
    assert result["max_drawdown"] == max_drawdown(equity)
    assert list(METRIC_LABELS.values()) == ["Toplam Getiri", "Yıllık Getiri", "Yıllık Volatilite", "Sharpe Oranı",
                                            "En Büyük Düşüş"]


def test_buy_and_hold_is_a_backtest_with_full_position():
    close = _prices()
    expected = run_backtest(close, pd.Series(1, index=close.index), cost_bps=10)
    pd.testing.assert_frame_equal(run_buy_and_hold(close, cost_bps=10), expected)


def test_comparison_table_uses_the_shared_metrics():
    strategy, benchmark = _prices(seed=1), _prices(seed=2)
    table = comparison_table(strategy, benchmark)
    assert list(table.index) == list(METRIC_LABELS.values())
    for key, label in METRIC_LABELS.items():
        assert table.loc[label, "Strateji"] == pytest.approx(equity_metrics(strategy)[key])
        assert table.loc[label, "Fark"] == pytest.approx(equity_metrics(strategy)[key] - equity_metrics(benchmark)[key])


def test_both_registries_load_plugins_through_one_function(monkeypatch):
    import stratlab.indicators.registry as indicators
    import stratlab.plugins as plugins
    import stratlab.strategies.registry as strategies

    calls = []
    monkeypatch.setattr(indicators, "import_submodules", lambda package: calls.append(package) or ["a"])
    monkeypatch.setattr(strategies, "import_submodules", lambda package: calls.append(package) or ["b"])
    assert indicators.load_plugins() == ["a"] and strategies.load_plugins() == ["b"]
    assert calls == ["stratlab.indicators.plugins", "stratlab.strategies.plugins"]
    with pytest.raises(ModuleNotFoundError):
        plugins.import_submodules("stratlab.yok_boyle_paket")
