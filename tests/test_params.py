'''Strateji parametreleri, hareketli ortalama turu secimi ve arayuz parametre tanimlari icin testler (G-038).'''

import pandas as pd
import pytest

from stratlab.strategies.ma_crossover import ma_crossover_positions
from stratlab.strategies import STRATEGY_PARAMS, STRATEGIES
from stratlab.ui.params import PARAM_SPECS, build_strategy
from stratlab.ui.logic import run_selected
from tests.helpers import load_fixture


def test_ma_crossover_ma_type_parameter():
    '''ma_crossover_positions fonksiyonunun ma_type parametresini dogru calistirdigini test eder.'''
    df = load_fixture("yukselen")
    close = df["close"]
    
    res_default = ma_crossover_positions(close, 5, 20)
    res_sma = ma_crossover_positions(close, 5, 20, ma_type="sma")
    pd.testing.assert_series_equal(res_default, res_sma)
    
    res_ema = ma_crossover_positions(close, 5, 20, ma_type="ema")
    assert len(res_ema) == len(close)
    
    with pytest.raises(ValueError):
        ma_crossover_positions(close, 5, 20, ma_type="invalid_type")


def test_param_specs_and_defaults():
    '''PARAM_SPECS icindeki varsayilanlarin STRATEGY_PARAMS ile uyumlu oldugunu test eder.'''
    for strat_name, default_params in STRATEGY_PARAMS.items():
        assert strat_name in PARAM_SPECS
        specs = PARAM_SPECS[strat_name]
        for param_name, default_val in default_params.items():
            assert param_name in specs
            assert specs[param_name]["default"] == default_val
            
    # ma_crossover icin ma_type kontrolu
    assert "ma_type" in PARAM_SPECS["ma_crossover"]
    assert PARAM_SPECS["ma_crossover"]["ma_type"]["default"] == "sma"


def test_build_strategy():
    '''build_strategy fonksiyonunun parametreleri ve araliklari dogru dogruladigini test eder.'''
    df = load_fixture("yukselen")
    close = df["close"]
    
    fn = build_strategy("ma_crossover", {"fast": 10, "slow": 30, "ma_type": "ema"})
    res_built = fn(close)
    res_expected = ma_crossover_positions(close, 10, 30, ma_type="ema")
    pd.testing.assert_series_equal(res_built, res_expected)
    
    # Gecersiz parametre (aralik disi veya hatali)
    with pytest.raises(ValueError):
        build_strategy("ma_crossover", {"fast": 50, "slow": 20})
        
    with pytest.raises(ValueError):
        build_strategy("rsi_reversion", {"low": 999.0})


def test_run_selected_with_params():
    '''run_selected fonksiyonunun params parametresini destekledigini test eder.'''
    df = load_fixture("yukselen")
    # Mock source for load_prices
    def mock_source(ticker, start, end):
        return df.reset_index()
        
    res_default = run_selected("THYAO.IS", "ma_crossover", "2025-01-02", "2025-03-26", cost_bps=10.0, source=mock_source)
    res_custom = run_selected("THYAO.IS", "ma_crossover", "2025-01-02", "2025-03-26", cost_bps=10.0, source=mock_source, params={"fast": 5, "slow": 10})
    
    assert not res_default["strat_equity"].equals(res_custom["strat_equity"])
