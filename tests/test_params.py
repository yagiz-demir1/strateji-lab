"""Strateji parametreleri, hareketli ortalama türü seçimi ve arayüz parametre tanımları için testler (G-038)."""

import pandas as pd
import pytest

from stratlab.strategies.ma_crossover import ma_crossover_positions
from stratlab.strategies import STRATEGY_PARAMS, STRATEGIES
from stratlab.ui.params import PARAM_SPECS, build_strategy
from stratlab.ui.logic import run_selected
from tests.helpers import load_fixture


def test_ma_crossover_ma_type_parameter():
    """ma_crossover_positions fonksiyonunun ma_type parametresini doğru çalıştırdığını test eder."""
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
    """PARAM_SPECS içindeki varsayılanların STRATEGY_PARAMS ile uyumlu olduğunu test eder."""
    for strat_name, default_params in STRATEGY_PARAMS.items():
        assert strat_name in PARAM_SPECS
        specs = PARAM_SPECS[strat_name]
        for param_name, default_val in default_params.items():
            assert param_name in specs
            assert specs[param_name]["default"] == default_val

    # ma_crossover için ma_type kontrolü
    assert "ma_type" in PARAM_SPECS["ma_crossover"]
    assert PARAM_SPECS["ma_crossover"]["ma_type"]["default"] == "sma"


def test_build_strategy():
    """build_strategy fonksiyonunun parametreleri ve aralıkları doğru doğruladığını test eder."""
    df = load_fixture("yukselen")
    close = df["close"]

    fn = build_strategy("ma_crossover", {"fast": 10, "slow": 30, "ma_type": "ema"})
    res_built = fn(close)
    res_expected = ma_crossover_positions(close, 10, 30, ma_type="ema")
    pd.testing.assert_series_equal(res_built, res_expected)

    # Geçersiz parametre (aralık dışı veya hatalı)
    with pytest.raises(ValueError):
        build_strategy("ma_crossover", {"fast": 50, "slow": 20})

    with pytest.raises(ValueError):
        build_strategy("rsi_reversion", {"low": 999.0})


def test_build_strategy_defaults_match_wrappers():
    """Parametre verilmeyince her strateji STRATEGIES'teki varsayılan sürümle aynı sonucu verir."""
    close = load_fixture("dalgali")["close"]
    for name in STRATEGIES:
        pd.testing.assert_series_equal(build_strategy(name, {})(close), STRATEGIES[name](close))


def test_run_selected_with_params(tmp_path):
    """run_selected fonksiyonunun params parametresini desteklediğini test eder."""
    df = load_fixture("yukselen")

    def mock_source(ticker, start, end):
        return df

    common = dict(cost_bps=10.0, source=mock_source, cache_dir=str(tmp_path / "cache"))
    res_default = run_selected("THYAO.IS", "ma_crossover", "2025-01-02", "2025-03-26", **common)
    res_none = run_selected("THYAO.IS", "ma_crossover", "2025-01-02", "2025-03-26", params=None, **common)
    res_custom = run_selected("THYAO.IS", "ma_crossover", "2025-01-02", "2025-03-26",
                              params={"fast": 5, "slow": 10}, **common)

    # İkinci çalıştırma önbellekten okur ve indeks sıklığı (freq) bilgisi eklenir; sadece değerler karşılaştırılır.
    pd.testing.assert_series_equal(res_default["strat_equity"], res_none["strat_equity"], check_freq=False)
    assert not res_default["strat_equity"].equals(res_custom["strat_equity"])
