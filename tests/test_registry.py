"""Strateji kayıt sistemi ve eklentileri test modülü (G-047)."""

import sys
import pandas as pd
import pytest

from stratlab.strategies.registry import StrategyDef, register, get, names, load_plugins
from stratlab.strategies import STRATEGIES, STRATEGY_PARAMS
from stratlab.ui.params import build_strategy, PARAM_SPECS


def test_registry_basics(tmp_path):
    """Kayıt sisteminin temel işlevlerini (kayıt, getirme, mükerrer kontrolü) test eder."""
    def dummy_func(prices, **kwargs):
        return pd.Series(0, index=prices.index)

    defn = StrategyDef(
        name="_test_dummy_",
        func=dummy_func,
        param_specs={},
        card=None
    )
    
    register(defn)
    assert "_test_dummy_" in names()
    assert get("_test_dummy_") is defn

    with pytest.raises(ValueError):
        register(defn)


def test_builtin_strategies_registered():
    """Mevcut 5 strateji ve kural kurucunun kayıtlı olduğunu test eder."""
    expected = ["ma_crossover", "rsi_reversion", "momentum_12_1", "bollinger_breakout", "macd", "kural"]
    for name in expected:
        assert name in names()
        defn = get(name)
        assert isinstance(defn, StrategyDef)
        assert defn.func is not None


def test_plugin_loading(tmp_path):
    """Eklenti klasöründen modül yükleme işlevini test eder."""
    plugins_dir = tmp_path / "plugins"
    plugins_dir.mkdir()
    
    plugin_file = plugins_dir / "my_custom_plugin.py"
    plugin_file.write_text(
        "\nfrom stratlab.strategies.registry import StrategyDef, register\nimport pandas as pd\n\ndef my_pos(prices, **kwargs):\n    return pd.Series(1, index=prices.index)\n\ndef register_plugin():\n    register(StrategyDef(\"my_plugin_strat\", my_pos, {}, None))\n        ",
        encoding="utf-8"
    )

    sys.path.insert(0, str(tmp_path))
    try:
        load_plugins(str(plugins_dir))
        assert "my_plugin_strat" in names()
        defn = get("my_plugin_strat")
        dummy_prices = pd.DataFrame({"close": [100.0, 101.0, 102.0]})
        res = defn.func(dummy_prices)
        assert len(res) == 3
        assert (res == 1).all()
    finally:
        sys.path.pop(0)


def test_registry_execution_bounds():
    """Kayıtlı stratejilerin geçerli pozisyon aralığında değer ürettiğini test eder."""
    dummy_prices = pd.DataFrame({
        "close": [100.0, 102.0, 101.0, 105.0, 104.0],
        "high": [101.0, 103.0, 102.0, 106.0, 105.0],
        "low": [99.0, 101.0, 100.0, 104.0, 103.0]
    }, index=pd.date_range("2024-01-01", periods=5))

    for name in names():
        defn = get(name)
        if name == "kural":
            continue
        try:
            res = defn.func(dummy_prices)
        except TypeError:
            res = defn.func(dummy_prices["close"])
        
        assert isinstance(res, pd.Series)
        assert len(res) == len(dummy_prices)
        assert res.between(-1, 1).all()
