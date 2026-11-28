"""Backtest motoru ve işlem metriklerinin genelleştirilmiş (kesirli ve açığa satış) testleri (G-044)."""

import pytest
import pandas as pd
import numpy as np
from stratlab.engine.backtest import run_backtest
from stratlab.metrics.trades import trade_count, hit_rate

def test_run_backtest_invalid_positions():
    """Pozisyonlar [-1, 1] aralığı dışında veya NaN ise ValueError fırlatılmalı."""
    close = pd.Series([100, 110])
    # Üst sınır
    with pytest.raises(ValueError):
        run_backtest(close, pd.Series([1.1, 1.0]))
    # Alt sınır
    with pytest.raises(ValueError):
        run_backtest(close, pd.Series([-1.5, 0.0]))
    # NaN
    with pytest.raises(ValueError):
        run_backtest(close, pd.Series([0.5, np.nan]))

def test_run_backtest_proportional_cost():
    """Maliyet işlem büyüklüğüyle (pozisyon değişimi) orantılı olmalı."""
    close = pd.Series([100, 100, 100])
    cost_bps = 100.0 # %1 maliyet
    
    # 1. Tam pozisyon (0 -> 1): maliyet %1
    res1 = run_backtest(close, pd.Series([1.0, 1.0, 1.0]), cost_bps=cost_bps)
    # 2. Yarım pozisyon (0 -> 0.5): maliyet %0.5
    res2 = run_backtest(close, pd.Series([0.5, 0.5, 0.5]), cost_bps=cost_bps)
    # 3. Yönde değişim (-1 -> 1): değişim 2 birim, maliyet %2
    res3 = run_backtest(close, pd.Series([-1.0, 1.0, 1.0]), cost_bps=cost_bps)

    # Başlangıç maliyeti testi
    assert pytest.approx(res1["equity"].iloc[0]) == 0.99
    assert pytest.approx(res2["equity"].iloc[0]) == 0.995
    assert pytest.approx(res3["equity"].iloc[0]) == 0.99

    # Pozisyon değişimi maliyeti testi
    # res3'te 1. günde -1'den 1'e geçiş var. 
    # 0. gün: 1.0 -> 0.99 (maliyet %1)
    # 1. gün: 0.99 -> 0.99 * 0.98 = 0.9702 (maliyet %2)
    assert pytest.approx(res3["equity"].iloc[1]) == 0.9702

def test_run_backtest_short_selling():
    """Açığa satışta (-1) fiyat düşerken sermaye artmalı."""
    close = pd.Series([100, 90])
    positions = pd.Series([-1.0, -1.0])
    # Maliyetsiz test
    res = run_backtest(close, positions, cost_bps=0)
    # Fiyat %10 düştü, pozisyon -1, getiri %10 olmalı
    assert pytest.approx(res["equity"].iloc[1]) == 1.10

def test_trade_count_general():
    """İşlem sayısı tanımı: aynı işaretli kesintisiz dizi bir işlemdir."""
    # 0. gün: 0 -> 1 (İşlem 1 başlar)
    # 3. gün: 1 -> 0 (İşlem 1 biter)
    # 4. gün: 0 -> -1 (İşlem 2 başlar)
    # 6. gün: -1 -> 0.5 (İşlem 2 biter, İşlem 3 başlar)
    # 8. gün: 0.5 -> 0 (İşlem 3 biter)
    # Toplam 3 işlem
    pos = pd.Series([0, 1, 1, 0, -1, -1, 0.5, 0.5, 0])
    assert trade_count(pos) == 3

def test_hit_rate_general():
    """İsabet oranı kesirli ve açığa satış işlemlerini doğru hesaplamalı."""
    # İşlem 1 (Alım): 100 -> 110 (Kârlı)
    # İşlem 2 (Kısa): 110 -> 100 (Kârlı)
    # İşlem 3 (Kesirli Alım): 100 -> 90 (Zararlı)
    # İsabet oranı: 2/3 = 0.66...
    close = pd.Series([100, 105, 110, 110, 105, 100, 100, 95, 90])
    pos =   pd.Series([1,   1,   0,   -1,  -1,  0,   0.5, 0.5, 0])
    assert pytest.approx(hit_rate(close, pos)) == 2/3

def test_run_backtest_example():
    """G-044 örneğindeki hesaplama doğrulanmalı."""
    # 0.5 pozisyon açılışı: cost = 10 bps / 10000 * 0.5 = 0.0005
    # Equity = 1 - 0.0005 = 0.9995
    close = pd.Series([100, 100])
    pos = pd.Series([0.5, 0.5])
    res = run_backtest(close, pos, cost_bps=10)
    assert pytest.approx(res["equity"].iloc[1]) == 0.9995
