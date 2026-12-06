"""Portföy motorunda nakit getirisi testleri (G-121)."""

import numpy as np
import pandas as pd
import pytest

from stratlab.engine.portfolio import run_portfolio, equal_weight
from stratlab.research.evaluate import evaluate_candidate


def test_run_portfolio_none_cash_matches_default():
    index = pd.bdate_range("2023-01-02", "2023-01-10") # Mon to Tue next week (7 days)
    closes = pd.DataFrame({"A": [10, 11, 10, 12, 11, 13, 12], "B": [20, 19, 21, 20, 22, 21, 23]}, index=index)
    weights = pd.DataFrame({"A": [0.5] * 7, "B": [0.2] * 7}, index=index)
    
    res1 = run_portfolio(closes, weights, cost_bps=10)
    res2 = run_portfolio(closes, weights, cost_bps=10, cash_returns=None)
    
    pd.testing.assert_frame_equal(res1, res2)


def test_run_portfolio_idle_weight_earns_interest():
    index = pd.bdate_range("2023-01-02", "2023-01-06") # Monday to Friday (5 days)
    closes = pd.DataFrame({"A": [10, 10, 10, 10, 10]}, index=index)  # Fiyat sabit
    # %40 yatırım, %60 boşta
    weights = pd.DataFrame({"A": [0.4, 0.4, 0.4, 0.4, 0.4]}, index=index)
    # Günlük %1 faiz
    cash = pd.Series(0.01, index=index)
    
    res = run_portfolio(closes, weights, cost_bps=0, cash_returns=cash)
    
    # İlk gün maliyet 0, getiri 0 -> equity 1.0
    # 2. gün: 1.0 * (1 + 0.4*0 + 0.6*0.01) = 1.006
    # 3. gün: 1.006 * 1.006 = 1.012036
    expected = (1.006) ** (len(index) - 1)
    assert res["equity"].iloc[-1] == pytest.approx(expected)


def test_run_portfolio_fully_invested_no_extra_cash():
    index = pd.bdate_range("2023-01-02", "2023-01-06")
    closes = pd.DataFrame({"A": [10, 11, 12, 13, 14]}, index=index)
    weights = pd.DataFrame({"A": [1.0, 1.0, 1.0, 1.0, 1.0]}, index=index)
    cash = pd.Series(0.05, index=index)
    
    res_with = run_portfolio(closes, weights, cost_bps=0, cash_returns=cash)
    res_without = run_portfolio(closes, weights, cost_bps=0, cash_returns=None)
    
    pd.testing.assert_frame_equal(res_with, res_without)


def test_run_portfolio_zero_weights_earns_full_interest():
    index = pd.bdate_range("2023-01-02", "2023-01-06")
    closes = pd.DataFrame({"A": [10, 11, 12, 13, 14]}, index=index)
    weights = pd.DataFrame({"A": [0.0, 0.0, 0.0, 0.0, 0.0]}, index=index)
    cash = pd.Series(0.01, index=index)
    
    res = run_portfolio(closes, weights, cost_bps=0, cash_returns=cash)
    expected = (1.01) ** (len(index) - 1)
    assert res["equity"].iloc[-1] == pytest.approx(expected)


def test_run_portfolio_validations():
    index = pd.bdate_range("2023-01-02", "2023-01-06")
    closes = pd.DataFrame({"A": [10, 11, 12, 13, 14]}, index=index)
    weights = pd.DataFrame({"A": [0.5] * 5}, index=index)
    
    # Tarih hatası
    bad_index = pd.bdate_range("2023-01-03", "2023-01-07")
    with pytest.raises(ValueError, match="cash_returns"):
        run_portfolio(closes, weights, cash_returns=pd.Series(0.01, index=bad_index))
        
    # NaN hatası
    cash_nan = pd.Series(0.01, index=index)
    cash_nan.iloc[2] = np.nan
    with pytest.raises(ValueError, match="cash_returns"):
        run_portfolio(closes, weights, cash_returns=cash_nan)


def test_evaluate_candidate_uses_risk_free_for_sharpe():
    index = pd.bdate_range("2023-01-02", "2023-01-20")
    frames = {"A": pd.DataFrame({"close": np.linspace(10, 15, len(index))}, index=index)}
    # %50 yatırım
    positions = {"A": pd.Series(0.5, index=index)}
    cash = pd.Series(0.001, index=index)  # Nakit faizi
    rf = pd.Series(0.005, index=index)    # Ölçüm faizi (daha yüksek)
    
    # Case 1: rf yoksa cash kullanılır
    res1 = evaluate_candidate(frames, positions, cost_bps=0, cash_returns=cash)
    # Case 2: rf varsa o kullanılır
    res2 = evaluate_candidate(frames, positions, cost_bps=0, cash_returns=cash, risk_free=rf)
    
    # Getiriler aynı olmalı (sermaye cash ile hesaplandı)
    assert res1["metrics"]["total_return"] == res2["metrics"]["total_return"]
    # Sharpe rf daha yüksek olduğu için res2'de daha düşük olmalı
    assert res1["metrics"]["sharpe"] > res2["metrics"]["sharpe"]
