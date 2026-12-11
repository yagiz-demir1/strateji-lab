"""Parametre taramasının kayan pencere hesabı toplu yapılır, sonuç aynı kalır (G-241, Yağız 11.12).

Eskiden her pencere × her kombinasyon için ayrı bir pandas Sharpe hesabı yapılıyordu (36 kombinasyon × 17 pencere =
612 çağrı, taramanın süresinin ~2/3'ü). Yeni hesap kombinasyonların günlük getirilerini tek tabloda tutar ve her
pencerede hepsinin Sharpe'ını birlikte çıkarır. Seçilen parametreler ve getiriler eski yöntemle birebir aynıdır.
"""

import math

import numpy as np
import pandas as pd
import pytest

from vela.engine.backtest import run_backtest, run_buy_and_hold
from vela.metrics.basic import sharpe
from vela.validation import code_sweep
from vela.validation.code_sweep import sweep_report
from vela.validation.walkforward import walk_forward_splits

INDEX = pd.bdate_range("2008-01-01", "2023-12-29")


def close_series(seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0.0003, 0.015, len(INDEX)))), index=INDEX)


def grid_results(close, short=False):
    """SMA kesişimi ızgarası: 5 × 5 kombinasyon; `short` ise nakit yerine açığa satış (sermaye çok düşebilir)."""
    results = []
    for fast in (5, 10, 15, 20, 30):
        for slow in (40, 60, 80, 120, 200):
            above = close.rolling(fast).mean() > close.rolling(slow).mean()
            positions = above.astype(float) if not short else above.astype(float) * 2 - 1
            results.append({"params": {"hizli": fast, "yavas": slow}, "positions": positions, "error": None})
    results.append({"params": {"hizli": 1, "yavas": 1}, "positions": pd.Series(0.0, index=close.index), "error": None})
    results.append({"params": {"hizli": 0, "yavas": 0}, "positions": None, "error": "bozuk"})
    return results


def old_walk_forward(results, close, cost_bps, risk_free=None):
    """Eski yöntem: her pencere ve her aday için `sharpe()`; adaylar Sharpe'a göre azalan sırada gezilir."""
    working = []
    for item in results:
        if item["positions"] is None:
            continue
        equity = run_backtest(close, item["positions"], cost_bps=cost_bps)["equity"]
        value = sharpe(equity, cash_returns=risk_free)
        working.append({"params": item["params"], "equity": equity,
                        "sharpe": float(value) if value is not None and math.isfinite(value) else 0.0})
    working.sort(key=lambda c: c["sharpe"], reverse=True)
    bench = run_buy_and_hold(close, cost_bps=cost_bps)["equity"]
    windows = []
    for train, test in walk_forward_splits(close.index):
        best, best_sr = None, -float("inf")
        for cand in working:
            value = sharpe(cand["equity"].loc[train], cash_returns=None if risk_free is None else risk_free.loc[train])
            value = 0.0 if value is None or not math.isfinite(value) else value
            if best is None or value > best_sr:
                best, best_sr = cand, value
        windows.append({"params": best["params"],
                        "test_return": float(best["equity"].loc[test[-1]] / best["equity"].loc[train[-1]] - 1.0),
                        "bench_return": float(bench.loc[test[-1]] / bench.loc[train[-1]] - 1.0)})
    return windows


@pytest.mark.parametrize("seed, short, with_cash", [(0, False, False), (1, False, True), (2, True, False),
                                                    (3, True, True), (4, False, False)])
def test_walk_forward_matches_the_old_method(seed, short, with_cash):
    close = close_series(seed)
    results = grid_results(close, short)
    risk_free = pd.Series(0.0004, index=close.index) if with_cash else None
    report = sweep_report(results, close, cost_bps=10, risk_free=risk_free)
    expected = old_walk_forward(results, close, 10, risk_free)
    windows = report["walk_forward"]["windows"]
    assert len(windows) == len(expected) > 5
    for new, old in zip(windows, expected):
        assert new["params"] == old["params"]
        assert new["test_return"] == pytest.approx(old["test_return"], rel=1e-12)
        assert new["bench_return"] == pytest.approx(old["bench_return"], rel=1e-12)


def test_walk_forward_with_a_ruined_candidate_matches_the_old_method():
    """Sermayesi sıfıra inen aday (açığa satışta fiyat bir günde ikiye katlanır) eski yöntemdeki gibi değerlendirilir."""
    close = close_series(5)
    close.iloc[350:] *= 2.0  # 350. günde +%100
    results = grid_results(close)
    ruin = pd.Series(0.0, index=close.index)
    ruin.iloc[300:900] = -1.0
    results.append({"params": {"hizli": 9, "yavas": 9}, "positions": ruin, "error": None})
    equity = run_backtest(close, ruin, cost_bps=0)["equity"]
    assert equity.min() <= 1e-9  # aday gerçekten battı
    report = sweep_report(results, close, cost_bps=0)
    expected = old_walk_forward(results, close, 0)
    assert [w["params"] for w in report["walk_forward"]["windows"]] == [w["params"] for w in expected]
    for new, old in zip(report["walk_forward"]["windows"], expected):
        assert new["test_return"] == pytest.approx(old["test_return"], rel=1e-12, nan_ok=True)


def test_walk_forward_does_not_call_sharpe_per_window_and_candidate(monkeypatch):
    """26 çalışan kombinasyon × 13 pencere = 338 ayrı Sharpe hesabı yapılmaz (en fazla kombinasyon başına bir)."""
    close = close_series(0)
    results = grid_results(close)
    calls = {"n": 0}

    def counting(*args, **kwargs):
        calls["n"] += 1
        return sharpe(*args, **kwargs)

    monkeypatch.setattr(code_sweep, "sharpe", counting)
    report = sweep_report(results, close, cost_bps=10)
    assert report["walk_forward"]["count"] == 13
    assert calls["n"] <= 26, calls["n"]
