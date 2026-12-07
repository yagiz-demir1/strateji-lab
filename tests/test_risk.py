"""Risk yönetimi ve pozisyon boyutu (engine/risk.py): zarar kes, işlem başına risk, azami düşüş sınırı."""

import numpy as np
import pandas as pd
import pytest

from vela.engine.backtest import run_backtest
from vela.engine.risk import RiskRules, apply_trade_rules, halt_on_drawdown, stop_distance


def days(n):
    return pd.date_range("2020-01-01", periods=n, freq="B")


def test_inactive_rules_return_positions_unchanged():
    close = pd.Series([10.0, 11, 12, 13], index=days(4))
    pos = pd.Series([0.0, 1, 1, 0], index=close.index)
    out, info = apply_trade_rules(close, pos, distance=None, risk_pct=None)
    pd.testing.assert_series_equal(out, pos)
    assert info["stops"] == 0


def test_long_stop_exits_on_close_below_stop_and_waits_for_new_signal():
    close = pd.Series([100.0, 100, 97, 94, 95, 96, 96, 97], index=days(8))
    # Strateji 1. günden 5. güne kadar alımda, 6. günde çıkar, 7. günde yeniden girer.
    pos = pd.Series([0.0, 1, 1, 1, 1, 1, 0, 1], index=close.index)
    out, info = apply_trade_rules(close, pos, distance=pd.Series(0.05, index=close.index), risk_pct=None)
    # Giriş 100'den, zarar kes 95: 3. gün kapanış 94 ≤ 95 → çıkış. 4.–5. gün sinyal sürse de girilmez.
    assert out.tolist() == [0.0, 1, 1, 0, 0, 0, 0, 1]
    assert info["stops"] == 1


def test_short_stop_exits_on_close_above_stop():
    close = pd.Series([100.0, 100, 103, 106, 104], index=days(5))
    pos = pd.Series([0.0, -1, -1, -1, -1], index=close.index)
    out, info = apply_trade_rules(close, pos, distance=pd.Series(0.05, index=close.index), risk_pct=None)
    assert out.tolist() == [0.0, -1, -1, 0, 0]
    assert info["stops"] == 1


def test_direction_change_is_a_new_trade_even_after_stop():
    close = pd.Series([100.0, 100, 90, 89, 88], index=days(5))
    pos = pd.Series([0.0, 1, 1, -1, -1], index=close.index)
    out, info = apply_trade_rules(close, pos, distance=pd.Series(0.05, index=close.index), risk_pct=None)
    assert out.tolist() == [0.0, 1, 0, -1, -1]


def test_risk_per_trade_sizes_position_from_stop_distance_and_holds_size():
    close = pd.Series([100.0, 100, 101, 102, 103], index=days(5))
    pos = pd.Series([0.0, 1, 1, 1, 0], index=close.index)
    # Risk %1, zarar kes %4 → boyut 0,25; mesafe sonradan değişse de işlem boyunca aynı kalır.
    distance = pd.Series([0.04, 0.04, 0.10, 0.01, 0.04], index=close.index)
    out, info = apply_trade_rules(close, pos, distance=distance, risk_pct=1.0)
    assert out.tolist() == pytest.approx([0.0, 0.25, 0.25, 0.25, 0.0])
    assert info["avg_size"] == pytest.approx(0.25)
    assert info["trades"] == 1


def test_risk_size_never_exceeds_strategy_position():
    close = pd.Series([100.0, 100, 101], index=days(3))
    pos = pd.Series([0.0, 0.5, 0.5], index=close.index)
    out, _ = apply_trade_rules(close, pos, distance=pd.Series(0.005, index=close.index), risk_pct=2.0)
    assert out.tolist() == pytest.approx([0.0, 0.5, 0.5])  # 2 / 0,5 = 4 → en çok 1 kat


def test_loss_at_stop_is_about_risk_pct_of_equity():
    close = pd.Series([100.0, 100, 98, 96, 96], index=days(5))
    pos = pd.Series([0.0, 1, 1, 1, 1], index=close.index)
    out, _ = apply_trade_rules(close, pos, distance=pd.Series(0.04, index=close.index), risk_pct=1.0)
    equity = run_backtest(close, out)["equity"]
    assert equity.iloc[-1] == pytest.approx(0.99, abs=2e-4)  # %4 düşüş × 0,25 boyut ≈ %1 kayıp (motor oranı her gün korur)


def test_no_entry_while_stop_distance_is_unknown():
    close = pd.Series([100.0, 100, 101, 102], index=days(4))
    pos = pd.Series([1.0, 1, 1, 1], index=close.index)
    distance = pd.Series([np.nan, np.nan, 0.05, 0.05], index=close.index)  # ATR ısınması
    out, _ = apply_trade_rules(close, pos, distance=distance, risk_pct=1.0)
    assert out.tolist() == pytest.approx([0.0, 0.0, 0.2, 0.2])


def test_stop_distance_from_percent_and_atr():
    idx = days(20)
    prices = pd.DataFrame({"high": 101.0, "low": 99.0, "close": 100.0}, index=idx)
    pct = stop_distance(prices, RiskRules(stop_pct=3))
    assert pct.tolist() == pytest.approx([0.03] * 20)
    atr_based = stop_distance(prices, RiskRules(stop_atr=2, atr_window=14))
    assert atr_based.iloc[:13].isna().all()
    assert atr_based.iloc[-1] == pytest.approx(0.04)  # ATR 2 × 2 / 100
    assert stop_distance(prices, RiskRules()) is None


def test_rules_validation():
    with pytest.raises(ValueError, match="zarar kes"):
        RiskRules(risk_pct=1)  # boyut için zarar kes mesafesi gerekir
    with pytest.raises(ValueError):
        RiskRules(stop_pct=2, stop_atr=2)  # ikisinden biri
    with pytest.raises(ValueError):
        RiskRules(max_drawdown_pct=0)
    assert not RiskRules().active
    assert RiskRules(max_drawdown_pct=20).active


def test_halt_on_drawdown_flattens_from_breach_day():
    idx = days(6)
    pos = pd.Series(1.0, index=idx)
    equity = pd.Series([1.0, 1.2, 1.1, 0.95, 1.0, 1.3], index=idx)  # zirve 1,2 → 0,95 = %20,8 düşüş
    out, day = halt_on_drawdown(pos, equity, 20)
    assert day == idx[3]
    assert out.tolist() == [1.0, 1, 1, 0, 0, 0]
    same, none = halt_on_drawdown(pos, equity, 25)
    assert none is None and same.equals(pos)


def test_halt_on_drawdown_for_portfolio_frame():
    idx = days(4)
    weights = pd.DataFrame({"A": [0.5] * 4, "B": [0.5] * 4}, index=idx)
    equity = pd.Series([1.0, 0.85, 0.9, 1.0], index=idx)
    out, day = halt_on_drawdown(weights, equity, 10)
    assert day == idx[1]
    assert out["A"].tolist() == [0.5, 0, 0, 0]
