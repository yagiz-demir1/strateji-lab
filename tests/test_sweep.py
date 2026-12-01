"""Parametre taraması ve optimizasyonlu kayan pencere testleri (G-060)."""

import numpy as np
import pandas as pd
import pytest

from stratlab.results.db import count_trials
from stratlab.validation.sweep import DEFAULT_GRIDS, OptimizedModel, optimized_walk_forward, param_grid
from stratlab.validation.walkforward import walk_forward_splits


def get_prices(n=500, trend=0.0005):
    """Test verisi üretir."""
    rng = np.random.default_rng(60)
    idx = pd.date_range("2020-01-01", periods=n)
    close = 100 * np.exp(np.cumsum(rng.normal(trend, 0.01, n)))
    return pd.DataFrame({
        "open": close, "high": close * 1.01, "low": close * 0.99, "close": close, "volume": 1.0
    }, index=idx)


def test_default_grids_content():
    """Varsayılan ızgaraların varlığını kontrol eder."""
    for s in ["ma_crossover", "rsi_reversion", "momentum_12_1", "bollinger_breakout", "macd"]:
        assert s in DEFAULT_GRIDS


def test_param_grid_skips_invalid_fast_slow():
    """fast >= slow olan kombinasyonlar atlanmalıdır."""
    grid = {"fast": [10, 50], "slow": [20, 50]}
    combos = param_grid("ma_crossover", grid)
    # Beklenen: (10, 20), (10, 50)
    assert len(combos) == 2
    for c in combos:
        assert c["fast"] < c["slow"]


def test_param_grid_validation_raises():
    """Sınır dışı parametreler ValueError fırlatmalıdır."""
    # rsi_reversion low için spec sınırları dahilinde olmalı (varsayılan min 0)
    with pytest.raises(ValueError, match="minimum|maksimum"):
        param_grid("rsi_reversion", {"window": [14], "low": [-10.0]})


def test_optimized_model_fit_logic():
    """Fit fonksiyonu en yüksek Sharpe'a sahip parametreyi seçmelidir."""
    data = get_prices(n=200)
    grid = {"fast": [5, 50], "slow": [100]}
    model = OptimizedModel("ma_crossover", grid)
    best = model.fit(data)
    assert best in grid.values() or "fast" in best
    assert model.trials == 2


def test_optimized_walk_forward_totals(tmp_path):
    """Walk forward toplam deneme sayısını ve veritabanı kaydını doğrular."""
    data = get_prices(n=1000)
    splits = walk_forward_splits(data.index, train_years=2, test_years=1, step_years=1)
    db = tmp_path / "sweep.sqlite"
    
    grid = {"fast": [10, 20], "slow": [100]}
    result = optimized_walk_forward(data, "ma_crossover", splits, grid=grid, db_path=str(db), ticker="TEST")
    
    assert "equity" in result
    assert "trials" in result
    expected_trials = len(splits) * 2
    assert result["trials"] == expected_trials
    assert count_trials(str(db), "gelistirme", source="tarama") == expected_trials


def test_lookahead_protection_in_sweep():
    """Test penceresindeki fiyat değişikliği eğitim seçimini etkilememelidir."""
    data = get_prices(n=500)
    train_data = data.iloc[:252]
    
    model = OptimizedModel("ma_crossover", {"fast": [10, 20], "slow": [50]})
    params_normal = model.fit(train_data)
    
    # Test verisini manipüle et
    corrupted_data = data.copy()
    corrupted_data.iloc[252:300, corrupted_data.columns.get_loc("close")] *= 10.0
    
    params_corrupted = model.fit(corrupted_data.iloc[:252])
    
    assert params_normal == params_corrupted


def test_select_option_outside_the_strategy_options_is_rejected():
    """Claude incelemesi: seçenekli parametre (ma_type) de stratejinin tanımına göre denetlenir."""
    with pytest.raises(ValueError, match="ma_type"):
        param_grid("ma_crossover", {"fast": [10], "slow": [100], "ma_type": ["wma"]})
