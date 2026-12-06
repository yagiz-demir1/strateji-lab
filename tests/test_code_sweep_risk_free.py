"""G-120: Tarama raporu ve günlük istatistiklerde risksiz getiri (risk_free) testleri."""

import numpy as np
import pandas as pd
import pytest

from stratlab.results.history import daily_stats
from stratlab.validation.code_sweep import sweep_report

@pytest.fixture
def data():
    index = pd.bdate_range("2023-01-01", periods=100)
    close = pd.Series(100.0 * np.exp(np.cumsum(np.random.normal(0.001, 0.01, 100))), index=index)
    # Günlük %0,05 faiz (~%13 yıllık)
    rf = pd.Series(0.0005, index=index)
    rf.iloc[0] = 0.0
    return close, rf

def test_daily_stats_risk_free(data):
    close, rf = data
    equity = close / close.iloc[0] # Al-tut sermayesi
    
    # 1. Nominal hesap
    plain = daily_stats(equity)
    assert plain is not None
    
    # 2. Risksiz getiriye göre hesap
    stats = daily_stats(equity, risk_free=rf)
    assert stats is not None
    assert stats["sr_daily"] < plain["sr_daily"]
    assert stats["n_days"] == plain["n_days"]
    
    # 3. Hatalar
    with pytest.raises(ValueError, match="risk_free"):
        daily_stats(equity, risk_free=rf.iloc[:-1])
    
    bad_rf = rf.copy()
    bad_rf.iloc[10] = np.nan
    with pytest.raises(ValueError, match="risk_free"):
        daily_stats(equity, risk_free=bad_rf)

def test_sweep_report_risk_free_impact(data):
    close, rf = data
    # İki strateji: Biri hep içeride, biri sadece 10 günde bir (nakit topluyor)
    always = pd.Series(1.0, index=close.index)
    rare = pd.Series(0.0, index=close.index)
    rare.iloc[::10] = 1.0
    
    results = [
        {"params": {"id": "always"}, "positions": always, "error": None},
        {"params": {"id": "rare"}, "positions": rare, "error": None}
    ]
    
    # 1. Nominal: 'rare' daha iyi görünebilir çünkü oynaklığı çok düşük ve faiz alıyor (varsayılan cash_returns=None ise almaz ama options'da verilir)
    # G-120'de asıl fark 'risk_free' parametresinin Sharpe payından bu faizi düşmesidir.
    report_nom = sweep_report(results, close, options={"cash_returns": rf})
    report_rf = sweep_report(results, close, options={"cash_returns": rf}, risk_free=rf)
    
    # Nominalde 'rare' birinci çıkabilir (düşük volatilite + faiz),
    # ama faize göre Sharpe'da (excess returns) 'always' daha yüksek getiri primi sunduğu için öne geçebilir.
    # Bu test sadece değerlerin farklılaştığını ve sıralamanın 'risk_free' ile değişebildiğini doğrular.
    assert report_rf["best"]["sharpe"] != report_nom["best"]["sharpe"]
    assert report_rf["benchmark"]["sharpe"] < report_nom["benchmark"]["sharpe"]

def test_sweep_report_validation(data):
    close, rf = data
    results = [{"params": {"k": 1}, "positions": pd.Series(1.0, index=close.index), "error": None}]
    
    with pytest.raises(ValueError, match="risk_free"):
        sweep_report(results, close, risk_free=rf.iloc[:-1])
        
    bad_rf = rf.copy()
    bad_rf.iloc[5] = np.nan
    with pytest.raises(ValueError, match="risk_free"):
        sweep_report(results, close, risk_free=bad_rf)
