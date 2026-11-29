"""Nakit getirili backtest ve Sharpe oranı testleri (G-051)."""

import pandas as pd
import numpy as np
import pytest
from stratlab.engine.backtest import run_backtest
from stratlab.metrics.basic import sharpe

def test_run_backtest_with_cash():
    """Nakit getirili backtest hesaplamasını test eder."""
    close = pd.Series([100, 110, 100], index=pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-03"]))
    # İlk gün sonu pozisyonu 0.5; ikinci gün p_prev=0.5, üçüncü gün p_prev=0.0
    positions = pd.Series([0.5, 0.0, 0.0], index=close.index)
    # Günlük %1 sabit nakit getirisi (test için yüksek oran)
    cash_returns = pd.Series([0.0, 0.01, 0.01], index=close.index)
    
    bt = run_backtest(close, positions, cash_returns=cash_returns)
    equity = bt["equity"]
    
    # 1. Gün: Başlangıç 1.0 (maliyet 0)
    assert equity.iloc[0] == 1.0
    
    # 2. Gün: p=0.5, fiyat_get = 0.1, nakit_get = 0.01
    # büyüme = 1 + 0.5 * 0.1 + (1 - 0.5) * 0.01 = 1 + 0.05 + 0.005 = 1.055
    assert pytest.approx(equity.iloc[1]) == 1.055
    
    # 3. Gün: p=0.0, fiyat_get = -0.0909, nakit_get = 0.01
    # büyüme = 1 + 0.0 * fiyat + (1 - 0.0) * 0.01 = 1.01
    # yeni_equity = 1.055 * 1.01 = 1.06555
    assert pytest.approx(equity.iloc[2]) == 1.06555

def test_run_backtest_cash_full_and_none():
    """Tam pozisyon ve tam nakit durumlarını test eder."""
    close = pd.Series([100, 110, 121], index=pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-03"]))
    cash_returns = pd.Series([0.0, 0.05, 0.05], index=close.index)
    
    # 1. Tam pozisyon (p=1): nakit getirisi etkisiz olmalı
    p_full = pd.Series([1, 1, 1], index=close.index)
    bt_full = run_backtest(close, p_full, cash_returns=cash_returns)
    bt_no_cash = run_backtest(close, p_full)
    pd.testing.assert_series_equal(bt_full["equity"], bt_no_cash["equity"])
    
    # 2. Tam nakit (p=0): sadece nakit getirisiyle büyümeli
    p_zero = pd.Series([0, 0, 0], index=close.index)
    bt_zero = run_backtest(close, p_zero, cash_returns=cash_returns)
    expected_zero = pd.Series([1.0, 1.05, 1.05 * 1.05], index=close.index)
    assert pytest.approx(bt_zero["equity"].tolist()) == expected_zero.tolist()

def test_run_backtest_length_mismatch():
    """Nakit getirisi uzunluğu hatalıysa ValueError fırlatılmasını test eder."""
    close = pd.Series([100, 110], index=pd.to_datetime(["2025-01-01", "2025-01-02"]))
    pos = pd.Series([1, 1], index=close.index)
    cash = pd.Series([0.01], index=close.index[:1])
    with pytest.raises(ValueError, match="uzunlukları aynı olmalıdır"):
        run_backtest(close, pos, cash_returns=cash)

def test_sharpe_with_cash_returns():
    """Nakit getirili Sharpe oranı hesaplamasını test eder."""
    # Günlük %1 getiri yapan bir strateji, günlük %0.5 nakit faizi
    # Fazla getiri her gün %0.5
    equity = pd.Series([1.0, 1.01, 1.01*1.01, 1.01**3, 1.01**4, 1.01**5])
    cash_returns = pd.Series([0.0, 0.005, 0.005, 0.005, 0.005, 0.005])
    
    # Nakit getirisiyle sharpe
    s_cash = sharpe(equity, cash_returns=cash_returns)
    
    # Nakit getirisiz sharpe (risksiz faiz olarak elle verilmiş %0.5 * 252)
    s_manual = sharpe(equity, risk_free=0.005 * 252)
    
    # İkisi de fazla getiri olarak günlük 0.005 kullandığı için aynı sonucu vermeli
    assert pytest.approx(s_cash) == s_manual

def test_sharpe_zero_cash_returns():
    """Nakit getirisi 0 iken Sharpe'ın eskisiyle aynı olduğunu test eder."""
    equity = pd.Series([1.0, 1.02, 1.01, 1.03, 1.04])
    s_old = sharpe(equity)
    s_new = sharpe(equity, cash_returns=pd.Series(0.0, index=equity.index))
    assert s_old == s_new
