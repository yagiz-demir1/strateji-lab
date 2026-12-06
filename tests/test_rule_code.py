"""rule_code modülü için birim testler (G-126)."""

import pytest
import pandas as pd
import numpy as np
from stratlab.strategies import rule_code
from stratlab.strategies.python_strategy import compile_strategy
from stratlab.strategies.sandbox import check_code
import stratlab.indicators.builtin  # Kayıt sistemini doldur

@pytest.fixture
def prices():
    index = pd.date_range("2023-01-01", periods=100)
    return pd.DataFrame({
        "open": np.linspace(100, 110, 100),
        "high": np.linspace(101, 111, 100),
        "low": np.linspace(99, 109, 100),
        "close": np.linspace(100, 110, 100),
        "volume": [1000] * 100
    }, index=index)

def ind(name, column=None, **params):
    return {"name": name, "params": params, "column": column}

def rule(left, op, right):
    return {"left": left, "op": op, "right": right}

def test_rules_to_code_basic():
    entry = [rule(ind("sma", window=20), ">", 50)]
    exit = [rule(ind("sma", window=20), "<", 40)]
    code = rule_code.rules_to_code("Basit", entry, exit)
    
    check_code(code)
    strat = compile_strategy(code)
    assert strat.name == "Basit"
    assert strat.params == {"sma_window": 20, "esik_1": 50.0, "esik_2": 40.0}

def test_rules_to_code_complex_joins(prices):
    entry = [
        rule(ind("close"), ">", ind("sma", window=50)),
        rule(ind("rsi", window=14), "<", 30)
    ]
    exit = [
        rule(ind("close"), "<", ind("sma", window=50)),
        rule(ind("rsi", window=14), ">", 70)
    ]
    code = rule_code.rules_to_code("Karma", entry, exit, entry_join="ve", exit_join="veya")
    check_code(code)
    strat = compile_strategy(code)
    pos = strat.positions(prices)
    assert isinstance(pos, pd.Series)

def test_parameter_deduplication():
    # Aynı gösterge tanımı tekrar ederse tek parametre
    r1 = rule(ind("sma", window=20), ">", 50)
    r2 = rule(ind("sma", window=20), "<", 30)
    code = rule_code.rules_to_code("Tekrar", [r1], [r2])
    strat = compile_strategy(code)
    assert "sma_window" in strat.params
    assert "sma_window_2" not in strat.params

def test_parameter_suffixing():
    # Farklı tanım için ek
    r1 = rule(ind("sma", window=20), ">", 50)
    r2 = rule(ind("sma", window=50), "<", 30)
    code = rule_code.rules_to_code("Suffix", [r1], [r2])
    strat = compile_strategy(code)
    assert "sma_window" in strat.params
    assert "sma_window_2" in strat.params

def test_variable_naming_collisions():
    # Giriş ve çıkış kurallarının değişken adları çakışmamalı
    entry = [rule(ind("sma", window=20), ">", 50), rule(ind("rsi", window=14), "<", 30)]
    exit = [rule(ind("sma", window=20), "<", 40), rule(ind("rsi", window=14), ">", 70)]
    code = rule_code.rules_to_code("Collision", entry, exit)
    # Kodun içinde c1, c2, c3, c4 gibi benzersiz adlar olmalı
    assert "c1 =" in code
    assert "c2 =" in code
    assert "c3 =" in code
    assert "c4 =" in code

def test_errors():
    valid_r = rule(ind("close"), ">", 10)
    # Boş ad
    with pytest.raises(ValueError, match="ad"):
        rule_code.rules_to_code(" ", [valid_r], [valid_r])
    # Boş giriş
    with pytest.raises(ValueError, match="giriş"):
        rule_code.rules_to_code("T", [], [valid_r])
    # Boş çıkış
    with pytest.raises(ValueError, match="çıkış"):
        rule_code.rules_to_code("T", [valid_r], [])
    # Bilinmeyen işlem
    with pytest.raises(ValueError, match="=="):
        rule_code.rules_to_code("T", [rule(ind("close"), "==", 10)], [valid_r])
    # Bilinmeyen gösterge
    with pytest.raises(ValueError, match="olmayan"):
        rule_code.rules_to_code("T", [rule(ind("olmayan"), ">", 1)], [valid_r])
    # Geçersiz yön
    with pytest.raises(ValueError, match="yön"):
        rule_code.rules_to_code("T", [valid_r], [valid_r], direction="flat")


def test_unknown_parameter_names_and_non_numbers_are_rejected():
    """Parametre adı ve değeri koda yazılır: göstergenin parametresi ve sayı olmayan girdi reddedilir (Claude, inceleme)."""
    close = {"name": "close", "params": {}, "column": None}
    bad_key = {"name": "sma", "params": {"window=1); x = (1": 5}, "column": None}
    with pytest.raises(ValueError, match="bilinmeyen parametre"):
        rule_code.rules_to_code("x", [{"left": bad_key, "op": ">", "right": 1}], [{"left": close, "op": "<", "right": 1}])
    bad_value = {"name": "sma", "params": {"window": "20"}, "column": None}
    with pytest.raises(ValueError, match="sayı olmalı"):
        rule_code.rules_to_code("x", [{"left": bad_value, "op": ">", "right": 1}], [{"left": close, "op": "<", "right": 1}])
    with pytest.raises(ValueError, match="eşik"):
        rule_code.rules_to_code("x", [{"left": close, "op": ">", "right": "1; import os"}], [{"left": close, "op": "<", "right": 1}])
